r"""Busca híbrida na base (palavra exata BM25 + significado), com fusão por ranking (RRF).

Uso:  .venv\Scripts\python.exe scripts\search.py "consulta" [-k 8] [--fonte TUG PNA2] [--pagina TUG 120] [--sem-traducao]
      .venv\Scripts\python.exe scripts\search.py --glossario "rebocador"   (consulta o glossário)
      .venv\Scripts\python.exe scripts\search.py "nevoeiro" --gravacoes  (trechos das gravações, com o tempo)

A consulta é expandida pelo glossário (traducao/glossario.csv): termos em português ganham o termo em inglês
e vice-versa, porque a maior parte da bibliografia está em inglês. --sem-traducao desliga a expansão.

Cada resultado traz: fonte, página do PDF (e página impressa, se houver), pontuação e o trecho.
--pagina CODIGO N  mostra o texto integral da página N (para ler o contexto antes de citar).
"""
import argparse, csv, json, re, sqlite3, sys, unicodedata
from pathlib import Path

import numpy as np
import truststore
truststore.inject_into_ssl()

BASE = Path(__file__).resolve().parents[1]
DB = BASE / "indice" / "base.sqlite"
EMB_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def fts_query(q, extra=()):
    terms = [t for t in re.findall(r"[\w./-]+", q, flags=re.UNICODE) if len(t) > 2]
    terms += [re.sub(r"[^\w ./-]", " ", e).strip() for e in extra]
    return " OR ".join(f'"{t}"' for t in dict.fromkeys(terms) if t) or '""'


def _n(s):
    s = unicodedata.normalize("NFD", s.lower())
    return " " + re.sub(r"[^a-z0-9 ]", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")) + " "


def expand(q):
    """Termos do glossário presentes na consulta -> termos na outra língua (os mais longos primeiro)."""
    f = BASE / "traducao" / "glossario.csv"
    if not f.exists():
        return []
    nq, hits = _n(q), []
    for r in csv.DictReader(f.open(encoding="utf-8-sig")):
        if r["fonte"] == "GLOSS-55" and len(r["termo_en"].split()) < 2:
            continue  # termos de uma palavra só do glossário genérico trazem mais ruído que ganho
        en = re.sub(r"\(.*?\)", "", r["termo_en"]).strip()
        pts = [re.sub(r"\(.*?\)", "", p).strip() for p in re.split(r"[;,]", r["termo_pt"]) if p.strip()]
        for side, other in [(pts, [en]), ([en], pts)]:
            for t in side:
                nt = re.sub(r"\s+", " ", _n(t))
                if len(nt.strip()) >= 4 and nt in re.sub(r"\s+", " ", nq):
                    hits.append((len(nt), nt, other))
    hits.sort(key=lambda h: -h[0])
    out, used = [], []
    for _, nt, other in hits:
        if any(nt.strip() in u for u in used):
            continue
        used.append(nt.strip())
        out += [o for o in other if o and o not in out]
    return out[:12]


def show_page(con, cod, pno):
    md = (BASE / "fontes" / f"{cod}.md").read_text(encoding="utf-8")
    m = re.search(rf"<!-- p\.{pno}(?: [^>]*)? -->\n(.*?)(?=\n<!-- p\.|\Z)", md, flags=re.S)
    print(f"=== {cod} p.{pno} ===\n{m.group(1) if m else '(página não encontrada)'}")


class Buscador:
    """Busca reutilizável (carrega o modelo e os vetores uma vez só). Usada pelo CLI e pelos testes (F3)."""

    def __init__(self):
        from fastembed import TextEmbedding
        self.con = sqlite3.connect(DB)
        self.emb = TextEmbedding(EMB_MODEL, cache_dir=str(BASE / "indice" / "modelos"))
        rows = self.con.execute("SELECT id, codigo, pagina, rotulo, vetor FROM trechos").fetchall()
        self.ids = np.array([r[0] for r in rows])
        self.meta = {r[0]: (r[1], r[2], r[3]) for r in rows}
        self.cods = np.array([r[1] for r in rows])
        self.mat = np.frombuffer(b"".join(r[4] for r in rows), dtype=np.float32).reshape(len(rows), -1)
        self.lang = {c["codigo"]: c.get("idioma", "en") for c in json.loads((BASE / "catalogo.json").read_text(encoding="utf-8"))}

    def buscar(self, q, k=8, fontes=None, traducao=True, intercalar=True):
        """Retorna (expansão, [(id, codigo, pagina_pdf, rotulo, score)])."""
        filt, params = "", []
        if fontes:
            filt = f" AND t.codigo IN ({','.join('?' * len(fontes))})"
            params = list(fontes)
        extra = expand(q) if traducao else []
        lex = self.con.execute(
            f"SELECT t.id FROM trechos_fts f JOIN trechos t ON t.id=f.rowid WHERE trechos_fts MATCH ?{filt} "
            f"ORDER BY bm25(trechos_fts) LIMIT 50", [fts_query(q, extra), *params]).fetchall()
        qv = np.asarray(next(iter(self.emb.embed([q + (" (" + "; ".join(extra) + ")" if extra else "")]))), dtype=np.float32)
        qv /= np.linalg.norm(qv) + 1e-9
        sims = self.mat @ qv
        if fontes:
            sims = np.where(np.isin(self.cods, fontes), sims, -9)
        sem = self.ids[np.argsort(-sims)[:50]]
        score = {}
        for rank, (i,) in enumerate(lex):
            score[i] = score.get(i, 0) + 1 / (60 + rank)
        for rank, i in enumerate(sem):
            score[int(i)] = score.get(int(i), 0) + 1 / (60 + rank)
        ranked = [i for i, _ in sorted(score.items(), key=lambda x: -x[1])]
        if intercalar and not fontes:  # alterna fontes em inglês e em português, para uma língua não esconder a outra
            en = [i for i in ranked[:200] if self.lang.get(self.meta[i][0], "en") == "en"]
            pt = [i for i in ranked[:200] if self.lang.get(self.meta[i][0], "en") == "pt"]
            ranked = [x for pair in zip(en, pt) for x in pair] + en[len(pt):] + pt[len(en):]
        return extra, [(i, *self.meta[i], score[i]) for i in ranked[:k]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("q", nargs="?")
    ap.add_argument("-k", type=int, default=8)
    ap.add_argument("--fonte", nargs="*")
    ap.add_argument("--pagina", nargs=2)
    ap.add_argument("--sem-traducao", action="store_true")
    ap.add_argument("--gravacoes", action="store_true", help="busca nas transcrições das gravações (tipo='gravacao')")
    ap.add_argument("--glossario", metavar="TERMO", help="consulta o glossário EN<->PT (trecho do termo, sem acento)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.glossario:
        nt = _n(a.glossario).strip()
        for r in csv.DictReader((BASE / "traducao" / "glossario.csv").open(encoding="utf-8-sig")):
            if nt in _n(r["termo_en"]) or nt in _n(r["termo_pt"]) or nt in _n(r["variantes"]):
                print(f"{r['termo_en']}  =  {r['termo_pt']}   [{r['fonte'].split(',')[0]}; {r['status']}]")
        return
    if a.pagina:
        return show_page(None, a.pagina[0], int(a.pagina[1]))
    if a.gravacoes:
        sys.path.insert(0, str(BASE))
        from pscpp import trechos
        return trechos.main(["buscar", a.q, "-k", str(a.k)])
    b = Buscador()
    extra, res = b.buscar(a.q, a.k, a.fonte, not a.sem_traducao)
    if extra:
        print("Expansão pelo glossário:", "; ".join(extra))
    for i, cod, pg, lab, s in res:
        txt = b.con.execute("SELECT texto FROM trechos WHERE id=?", (i,)).fetchone()[0]
        print(f"\n[{cod} | PDF p.{pg}{' | impressa ' + lab if lab else ''} | score {s:.4f}]\n{txt}")


if __name__ == "__main__":
    main()
