import argparse
import hashlib
import json
import re
import resource
import sqlite3
import sys
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from multiprocessing import get_context
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organon.corpus.embedding import encode, models_dir
from organon.corpus.index import PATH_SEPARATOR, index_text
from organon.corpus.search import RERANK_CANDIDATES, fts_match, rrf

TOP = 8
MATRIX_FOLDER = "organon-retrieval-test"
CANDIDATES = 50
SHARE_MARGIN = 0.02
MIN_INPUT_TOKENS = 400
KIB_PER_MIB = 1024
SHARE_DIGITS = 4
SECONDS_DIGITS = 2
MB_DIGITS = 1
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
PAGE_NUMBER = re.compile(r"\d+")
DEFAULT_LEGACY_LIMIT = 200
RERANKER = "BAAI/bge-reranker-v2-m3"
REPORT_FILE = Path("docs/analises/retrieval-test-2026-12.json")
LEGACY_QUESTIONS_SQL = (
    "SELECT texto, obra, paginas FROM questao WHERE texto IS NOT NULL AND obra IS NOT NULL"
    " AND paginas IS NOT NULL AND paginas != '' ORDER BY id LIMIT ?"
)
LEGACY_PASSAGES_SQL = "SELECT codigo, pagina, rotulo, texto FROM trechos WHERE codigo IN (SELECT value FROM json_each(?))"


class Status(StrEnum):
    OK = "ok"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class Passage:
    source: str
    path: tuple[str, ...]
    text: str
    page: int | None = None

    @property
    def indexed(self) -> str:
        return index_text(self.source, list(self.path), self.text)


@dataclass(frozen=True)
class Query:
    query: str
    expect_contains: str | None = None
    source: str | None = None
    pages: tuple[int, ...] = ()

    def hit(self, passage: Passage) -> bool:
        if self.expect_contains is not None:
            return self.expect_contains in passage.text
        return passage.source == self.source and passage.page in self.pages


@dataclass(frozen=True)
class VariantSpec:
    id: str
    model: str | None
    input_tokens: int | None
    reranker: str | None = None


@dataclass
class VariantResult:
    id: str
    model: str | None
    hits_top8: int
    queries: int
    share: float
    build_s: float
    peak_mb: float
    status: Status
    reranker: str | None = None
    size_gb: float | None = None
    input_tokens: int | None = None
    misses: list[str] = field(default_factory=list)


VARIANTS = [
    VariantSpec("a", None, None),
    VariantSpec(
        "b", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", 128
    ),
    VariantSpec("c", "intfloat/multilingual-e5-large", 512),
    VariantSpec("d", "jinaai/jina-embeddings-v3", 8192),
]


def read_markdown(path: Path) -> list[Passage]:
    passages: list[Passage] = []
    headings: list[tuple[int, str]] = []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8")):
        text = block.strip()
        match = HEADING.match(text) if "\n" not in text else None
        if match:
            level = len(match.group(1))
            headings = [*[h for h in headings if h[0] < level], (level, match.group(2))]
        elif text:
            passages.append(
                Passage(path.stem, tuple(title for _, title in headings), text)
            )
    return passages


def read_queries(path: Path) -> list[Query]:
    return [
        Query(item["query"], item["expect_contains"])
        for item in json.loads(path.read_text(encoding="utf-8"))
    ]


def read_legacy(
    desempenho: Path, indice: Path, limit: int
) -> tuple[list[Query], list[Passage]]:
    with sqlite3.connect(desempenho) as conn:
        rows = conn.execute(LEGACY_QUESTIONS_SQL, (limit,)).fetchall()
    queries = [
        Query(text, None, obra, tuple(int(n) for n in PAGE_NUMBER.findall(pages)))
        for text, obra, pages in rows
    ]
    with sqlite3.connect(indice) as conn:
        found = conn.execute(
            LEGACY_PASSAGES_SQL, (json.dumps(sorted({q.source for q in queries})),)
        ).fetchall()
    return queries, [
        Passage(code, (label or "",), text, page) for code, page, label, text in found
    ]


def lexical_index(passages: list[Passage], with_prefix: bool) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE VIRTUAL TABLE fts USING fts5(prefix, text, tokenize = 'unicode61 remove_diacritics 2')"
    )
    conn.executemany(
        "INSERT INTO fts (rowid, prefix, text) VALUES (?, ?, ?)",
        [
            (n, PATH_SEPARATOR.join([p.source, *p.path]) if with_prefix else "", p.text)
            for n, p in enumerate(passages)
        ],
    )
    return conn


def lexical_ranking(conn: sqlite3.Connection, query: str) -> list[int]:
    match = fts_match(query)
    if match is None:
        return []
    rows = conn.execute(
        "SELECT rowid FROM fts WHERE fts MATCH ? ORDER BY bm25(fts) LIMIT ?",
        (match, CANDIDATES),
    )
    return [int(row[0]) for row in rows]


def semantic_ranking(matrix: np.ndarray, query_vector: np.ndarray) -> list[int]:
    return [int(n) for n in np.argsort(-(matrix @ query_vector))[:CANDIDATES]]


def supported(model: str) -> dict[str, float] | None:
    from fastembed import TextEmbedding
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    listed = [
        *TextEmbedding.list_supported_models(),
        *TextCrossEncoder.list_supported_models(),
    ]
    return next(
        ({"size_gb": float(m["size_in_GB"])} for m in listed if m["model"] == model),
        None,
    )


def peak_mb() -> float:
    return round(
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / KIB_PER_MIB, MB_DIGITS
    )


def matrix_file(model_name: str, passages: list[Passage]) -> Path:
    digest = hashlib.sha256(model_name.encode("utf-8"))
    for passage in passages:
        digest.update(passage.indexed.encode("utf-8"))
    return Path(tempfile.gettempdir()) / MATRIX_FOLDER / f"{digest.hexdigest()}.npz"


def passage_matrix(model: object, model_name: str, passages: list[Passage]) -> tuple[np.ndarray, float]:
    path = matrix_file(model_name, passages)
    if path.is_file():
        stored = np.load(path)
        return stored["matrix"], float(stored["seconds"])
    started = time.perf_counter()
    matrix = np.vstack(encode(model, model_name, [p.indexed for p in passages], "passage"))
    seconds = time.perf_counter() - started
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, matrix=matrix, seconds=np.array(seconds))
    return matrix, seconds


def _ranker(
    spec: VariantSpec, passages: list[Passage], cache: str
) -> tuple[Callable[[str], list[int]], float]:
    if spec.model is None:
        started = time.perf_counter()
        lexical = lexical_index(passages, with_prefix=False)
        return (
            lambda query: lexical_ranking(lexical, query)
        ), time.perf_counter() - started
    from fastembed import TextEmbedding

    model = TextEmbedding(spec.model, cache_dir=cache)
    matrix, embed_s = passage_matrix(model, spec.model, passages)
    started = time.perf_counter()
    conn = lexical_index(passages, with_prefix=True)
    build_s = embed_s + time.perf_counter() - started

    def hybrid(query: str) -> list[int]:
        query_vector = encode(model, spec.model, [query], "query")[0]
        lists = [lexical_ranking(conn, query), semantic_ranking(matrix, query_vector)]
        return [
            int(key) for key, _ in rrf([[str(n) for n in ranking] for ranking in lists])
        ]

    if spec.reranker is None:
        return hybrid, build_s
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    reranker = TextCrossEncoder(spec.reranker, cache_dir=cache)

    def reranked(query: str) -> list[int]:
        candidates = hybrid(query)[:RERANK_CANDIDATES]
        scores = list(reranker.rerank(query, [passages[n].text for n in candidates]))
        return [
            n
            for _, n in sorted(
                zip(scores, candidates, strict=True), key=lambda pair: -pair[0]
            )
        ]

    return reranked, build_s


def run_variant(
    spec: VariantSpec, queries: list[Query], passages: list[Passage], cache: str
) -> VariantResult:
    rank, seconds = _ranker(spec, passages, cache)
    build_s = round(seconds, SECONDS_DIGITS)
    misses = [
        q.query
        for q in queries
        if not any(q.hit(passages[n]) for n in rank(q.query)[:TOP])
    ]
    hits = len(queries) - len(misses)
    return VariantResult(
        id=spec.id,
        model=spec.model,
        hits_top8=hits,
        queries=len(queries),
        share=round(hits / len(queries), SHARE_DIGITS) if queries else 0.0,
        build_s=build_s,
        peak_mb=peak_mb(),
        status=Status.OK,
        reranker=spec.reranker,
        input_tokens=spec.input_tokens,
        misses=misses,
    )


def unsupported(spec: VariantSpec, queries: list[Query]) -> VariantResult:
    return VariantResult(
        spec.id,
        spec.model,
        0,
        len(queries),
        0.0,
        0.0,
        0.0,
        Status.UNSUPPORTED,
        spec.reranker,
    )


def isolated(
    spec: VariantSpec, queries: list[Query], passages: list[Passage], cache: str
) -> VariantResult:
    needed = [name for name in (spec.model, spec.reranker) if name is not None]
    sizes = [supported(name) for name in needed]
    if any(size is None for size in sizes):
        return unsupported(spec, queries)
    started = time.perf_counter()
    with ProcessPoolExecutor(max_workers=1, mp_context=get_context("spawn")) as pool:
        result = pool.submit(run_variant, spec, queries, passages, cache).result()
    print(
        json.dumps({"variant": spec.id, "hits": result.hits_top8, "build_s": result.build_s,
                    "total_s": round(time.perf_counter() - started, SECONDS_DIGITS)}),
        file=sys.stderr,
        flush=True,
    )
    result.size_gb = round(
        sum(size["size_gb"] for size in sizes if size is not None), SECONDS_DIGITS
    )
    return result


def choose(results: list[VariantResult]) -> dict[str, str | bool | None]:
    models = [
        r
        for r in results
        if r.status == Status.OK and r.model is not None and r.reranker is None
    ]
    best = max((r.share for r in models), default=0.0)
    eligible = [
        r
        for r in models
        if r.share >= best - SHARE_MARGIN and (r.input_tokens or 0) > MIN_INPUT_TOKENS
    ]
    chosen = min(eligible, key=lambda r: r.size_gb or 0.0) if eligible else None
    reranked = next(
        (r for r in results if r.reranker is not None and r.status == Status.OK), None
    )
    gain = bool(
        chosen
        and reranked
        and reranked.model == chosen.model
        and reranked.share > chosen.share
    )
    return {"model": chosen.model if chosen else None, "reranker_default": gain}


def best_spec(results: list[VariantResult]) -> VariantSpec | None:
    ranked = [r for r in results if r.status == Status.OK and r.model is not None]
    if not ranked:
        return None
    top = max(ranked, key=lambda r: (r.share, -(r.size_gb or 0.0)))
    return VariantSpec("e", top.model, top.input_tokens, RERANKER)


def evaluate(
    queries: list[Query], passages: list[Passage], cache: str
) -> list[VariantResult]:
    results = [isolated(spec, queries, passages, cache) for spec in VARIANTS]
    rerank_spec = best_spec(results)
    if rerank_spec is None:
        return [*results, unsupported(VariantSpec("e", None, None, RERANKER), queries)]
    return [*results, isolated(rerank_spec, queries, passages, cache)]


def inputs_digest(queries_file: Path, corpus_files: list[Path]) -> str:
    digest = hashlib.sha256(repr(VARIANTS).encode("utf-8"))
    for path in [queries_file, *corpus_files]:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def reusable_report(path: Path, inputs: str) -> dict | None:
    if not path.is_file():
        return None
    stored = json.loads(path.read_text(encoding="utf-8"))
    return stored if stored.get("inputs") == inputs and stored["chosen"]["model"] else None


def recheck(
    stored: dict, queries: list[Query], passages: list[Passage], cache: str, inputs: str
) -> dict:
    spec = next(v for v in VARIANTS if v.model == stored["chosen"]["model"])
    result = isolated(spec, queries, passages, cache)
    return {
        "date": time.strftime("%Y-%m-%d"),
        "passages": len(passages),
        "inputs": inputs,
        "reused_report": str(REPORT_FILE),
        "variants": [asdict(result)],
        "chosen": stored["chosen"],
    }


def report(
    queries: list[Query],
    passages: list[Passage],
    cache: str,
    legacy: tuple[list[Query], list[Passage]] | None,
    inputs: str,
) -> dict:
    results = evaluate(queries, passages, cache)
    body: dict = {
        "date": time.strftime("%Y-%m-%d"),
        "passages": len(passages),
        "inputs": inputs,
        "variants": [asdict(r) for r in results],
        "chosen": choose(results),
    }
    if legacy is not None:
        body["legacy"] = [asdict(r) for r in evaluate(legacy[0], legacy[1], cache)]
    return body


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Retrieval test: compares index variants on known queries"
    )
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--legacy", type=Path, nargs=2, metavar=("DESEMPENHO_DB", "INDICE_DB")
    )
    parser.add_argument("--legacy-limit", type=int, default=DEFAULT_LEGACY_LIMIT)
    parser.add_argument("--cache", type=Path, default=None)
    parser.add_argument("--all", action="store_true", help="Measure every variant even when the committed report is current")
    args = parser.parse_args()
    cache = str(args.cache or models_dir())
    passages = [p for path in args.corpus for p in read_markdown(path)]
    legacy = (
        read_legacy(args.legacy[0], args.legacy[1], args.legacy_limit)
        if args.legacy
        else None
    )
    queries = read_queries(args.queries)
    inputs = inputs_digest(args.queries, args.corpus)
    stored = None if args.all or legacy else reusable_report(REPORT_FILE, inputs)
    body = (
        recheck(stored, queries, passages, cache, inputs)
        if stored
        else report(queries, passages, cache, legacy, inputs)
    )
    args.out.write_text(
        json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "chosen": body["chosen"],
                "shares": {v["id"]: v["share"] for v in body["variants"]},
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
