"""Ingestão da bibliografia: PDF/HTML -> Markdown com marcação de página -> trechos indexados.

Uso:  .venv\\Scripts\\python.exe scripts\\ingest.py [--catalogo catalogo.json] [--only COD ...] [--force] [--skip-ocr]

Por fonte:
- Texto por página. Se o PDF tem duas colunas, usa extração por layout (pymupdf4llm) para manter a ordem de leitura;
  senão, a extração simples (mais rápida).
- Página sem texto (escaneada): OCR com RapidOCR (pode ser adiado com --skip-ocr; a fonte fica marcada "ocr_pendente").
- Página impressa: detectada no cabeçalho/rodapé (número solto ou formato capítulo-página "3-16"); o deslocamento mais
  frequente entre número impresso e página do PDF é aplicado ao livro todo. Grava <!-- p.N impressa=X -->.
- Trechos de ~900 caracteres com sobreposição -> SQLite: FTS5 (palavra exata, BM25) + vetores (significado).
- Fontes já ingeridas são puladas, a menos que se use --force (permite retomar uma ingestão interrompida).
"""
import argparse, collections, json, re, sqlite3, sys, time, unicodedata
from pathlib import Path

import truststore
truststore.inject_into_ssl()  # usa os certificados do Windows (a rede inspeciona HTTPS)

import numpy as np
import pymupdf

BASE = Path(__file__).resolve().parents[1]
PILOT = BASE.parent
DB = BASE / "indice" / "base.sqlite"
EMB_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CHUNK, OVERLAP = 900, 150

_ocr = None


# ---------- utilidades ----------
def resolve(rel):
    """Acha o arquivo mesmo com diferenças de normalização Unicode (ex.: 'ª' em NFD)."""
    p = PILOT / rel
    if p.exists():
        return p
    parent, name = PILOT / Path(rel).parent, unicodedata.normalize("NFC", Path(rel).name)
    if not parent.exists():
        parent = next((d for d in (PILOT / Path(rel).parent.parent).iterdir()
                       if unicodedata.normalize("NFC", d.name) == unicodedata.normalize("NFC", Path(rel).parent.name)), None)
    if parent:
        for f in parent.iterdir():
            if unicodedata.normalize("NFC", f.name) == name:
                return f
    raise FileNotFoundError(rel)


def ocr_page(page):
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr = RapidOCR()
    pix = page.get_pixmap(dpi=200)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    if pix.n == 4:
        img = img[:, :, :3]
    res, _ = _ocr(img)
    return "\n".join(r[1] for r in (res or []))


def clean(t):
    t = t.replace("­", "")
    t = re.sub(r"(\w)-\n(\w)", r"\1\2", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def chunks(text):
    text = re.sub(r"\s+", " ", text).strip()
    i = 0
    while i < len(text):
        j = min(len(text), i + CHUNK)
        if j < len(text):
            k = text.rfind(". ", i + CHUNK // 2, j)
            if k != -1:
                j = k + 1
        yield text[i:j].strip()
        if j >= len(text):
            break
        i = max(j - OVERLAP, i + 1)


def is_two_column(doc):
    n = doc.page_count
    idx = list(range(0, n, max(1, n // 20)))
    hits = 0
    for i in idx:
        w = doc[i].rect.width
        bl = [b for b in doc[i].get_text("blocks") if len(b[4]) > 80]
        left = sum(1 for b in bl if b[2] < w * 0.55)
        right = sum(1 for b in bl if b[0] > w * 0.45)
        hits += left >= 2 and right >= 2
    return hits >= max(2, len(idx) * 0.3)


# ---------- página impressa ----------
NUM = re.compile(r"^\s*(?:page\s+|p\.\s*|–\s*|-\s*)?(\d{1,4})(?:\s*[–-])?\s*$|^\D{3,80}?\s(\d{1,4})\s*$|^\s*(\d{1,4})\s\D{3,80}$", re.I)
CHAP = re.compile(r"(?<![\d.])(\d{1,2})\s?[-–]\s?(\d{1,3})(?![\d.])")


def edge_lines(raw):
    lines = [l.strip() for l in raw.splitlines() if l.strip()]
    return lines[:3] + lines[-3:]


def printed_pages(raw_pages):
    """raw_pages: lista de textos simples (get_text) por página. Retorna lista de rótulos impressos ('' se desconhecido)."""
    n = len(raw_pages)
    # 1) formato capítulo-página (ex.: Miguens "3-16")
    chap = []
    for t in raw_pages:
        found = ""
        for l in edge_lines(t):
            if len(l) <= 90:
                m = CHAP.search(l)
                if m and int(m.group(2)) > 0:
                    found = f"{int(m.group(1))}-{int(m.group(2))}"
                    break
        chap.append(found)
    if sum(1 for c in chap if c) >= max(5, 0.3 * n):
        return chap, "capitulo-pagina"
    # 2) número simples com deslocamento constante
    offs = collections.Counter()
    for i, t in enumerate(raw_pages):
        seen = set()
        for l in edge_lines(t):
            m = NUM.match(l)
            if m:
                v = int(next(g for g in m.groups() if g))
                if 0 < v < 3000 and (v - (i + 1)) not in seen:
                    seen.add(v - (i + 1))
                    offs[v - (i + 1)] += 1
    if offs:
        off, cnt = offs.most_common(1)[0]
        if cnt >= max(5, 0.15 * n):
            return [str(i + 1 + off) if i + 1 + off > 0 else "" for i in range(n)], f"deslocamento {off:+d} ({cnt}/{n} págs.)"
    return [""] * n, "não detectada"


# ---------- banco ----------
def init_db(con):
    con.executescript("""
    CREATE TABLE IF NOT EXISTS fontes(codigo TEXT PRIMARY KEY, referencia TEXT, materia TEXT, arquivo TEXT,
                                      paginas INTEGER, paginas_ocr INTEGER, ingerido_em TEXT, qualidade TEXT);
    CREATE TABLE IF NOT EXISTS trechos(id INTEGER PRIMARY KEY, codigo TEXT, pagina INTEGER, rotulo TEXT, texto TEXT, vetor BLOB);
    CREATE VIRTUAL TABLE IF NOT EXISTS trechos_fts USING fts5(texto, content='trechos', content_rowid='id',
                                      tokenize='unicode61 remove_diacritics 2');
    """)
    cols = [r[1] for r in con.execute("PRAGMA table_info(fontes)")]
    if "qualidade" not in cols:
        con.execute("ALTER TABLE fontes ADD COLUMN qualidade TEXT")


def delete_source(con, cod):
    con.execute("DELETE FROM trechos_fts WHERE rowid IN (SELECT id FROM trechos WHERE codigo=?)", (cod,))
    con.execute("DELETE FROM trechos WHERE codigo=?", (cod,))
    con.execute("DELETE FROM fontes WHERE codigo=?", (cod,))


# ---------- extração ----------
def extract_pdf(path, skip_ocr):
    doc = pymupdf.open(path)
    n = doc.page_count
    raw = [doc[i].get_text("text") for i in range(n)]
    two_col = is_two_column(doc)
    texts = list(raw)
    if two_col:
        import pymupdf4llm
        for start in range(0, n, 50):
            pages = list(range(start, min(n, start + 50)))
            for i, ch in zip(pages, pymupdf4llm.to_markdown(doc, pages=pages, page_chunks=True, show_progress=False,
                                                           use_ocr=False, write_images=False, embed_images=False)):
                if len(ch["text"].strip()) >= 40:
                    texts[i] = ch["text"]
    ocr_done, ocr_pending = [], []
    for i in range(n):
        if len(texts[i].strip()) < 40:
            if skip_ocr:
                ocr_pending.append(i + 1)
            else:
                texts[i] = ocr_page(doc[i])
                raw[i] = texts[i]
                ocr_done.append(i + 1)
    labels, how = printed_pages(raw)
    return [clean(t) for t in texts], labels, {
        "modo": "layout (2 colunas)" if two_col else "simples",
        "pagina_impressa": how,
        "ocr_paginas": len(ocr_done),
        "ocr_pendente": ocr_pending,
        "paginas_vazias": sum(1 for t in texts if len(t.strip()) < 40),
    }


def extract_html(path):
    html = path.read_text(encoding="utf-8", errors="ignore")
    html = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
    text = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</h\d>", "\n", html)
    text = re.sub(r"<[^>]+>", " ", text)
    import html as h
    return [clean(h.unescape(text))], [""], {"modo": "html", "pagina_impressa": "n/a", "ocr_paginas": 0,
                                              "ocr_pendente": [], "paginas_vazias": 0}


def ingest(item, con, embedder, skip_ocr):
    cod = item["codigo"]
    path = resolve(item["arquivo"])
    t0 = time.time()
    texts, labels, q = extract_html(path) if path.suffix.lower() in (".html", ".htm") else extract_pdf(path, skip_ocr)

    out = [f"# {cod}\n\n> {item['referencia']}\n> Arquivo: {item['arquivo']}\n"]
    rows = []
    for i, (txt, lab) in enumerate(zip(texts, labels)):
        out.append(f"\n<!-- p.{i + 1}{' impressa=' + lab if lab else ''} -->\n{txt}\n")
        for c in chunks(txt):
            if len(c) > 60:
                rows.append((cod, i + 1, lab, c))
    (BASE / "fontes" / f"{cod}.md").write_text("".join(out), encoding="utf-8")

    delete_source(con, cod)
    vecs = list(embedder.embed([r[3] for r in rows], batch_size=64)) if rows else []
    for r, v in zip(rows, vecs):
        v = np.asarray(v, dtype=np.float32)
        v /= np.linalg.norm(v) + 1e-9
        cur = con.execute("INSERT INTO trechos(codigo,pagina,rotulo,texto,vetor) VALUES(?,?,?,?,?)", (*r, v.tobytes()))
        con.execute("INSERT INTO trechos_fts(rowid,texto) VALUES(?,?)", (cur.lastrowid, r[3]))
    q["trechos"] = len(rows)
    q["segundos"] = round(time.time() - t0)
    con.execute("INSERT OR REPLACE INTO fontes VALUES(?,?,?,?,?,?,datetime('now','localtime'),?)",
                (cod, item["referencia"], item["materia"], item["arquivo"], len(texts), q["ocr_paginas"],
                 json.dumps(q, ensure_ascii=False)))
    con.commit()
    pend = f", OCR pendente em {len(q['ocr_pendente'])} págs." if q["ocr_pendente"] else ""
    print(f"{cod}: {len(texts)} págs., {q['modo']}, impressa: {q['pagina_impressa']}, OCR {q['ocr_paginas']}{pend}, "
          f"{len(rows)} trechos, {q['segundos']}s", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalogo", default=str(BASE / "catalogo.json"))
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--skip-ocr", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    items = [i for i in json.loads(Path(a.catalogo).read_text(encoding="utf-8")) if not a.only or i["codigo"] in a.only]
    from fastembed import TextEmbedding
    embedder = TextEmbedding(EMB_MODEL, cache_dir=str(BASE / "indice" / "modelos"))
    DB.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(DB)
    init_db(con)
    done = {r[0] for r in con.execute("SELECT codigo FROM fontes WHERE qualidade IS NOT NULL")}
    for it in items:
        if it["codigo"] in done and not a.force:
            print(f"{it['codigo']}: já ingerido (use --force para refazer)", flush=True)
            continue
        try:
            ingest(it, con, embedder, a.skip_ocr)
        except Exception as e:  # uma fonte com problema não interrompe as outras
            print(f"{it['codigo']}: ERRO {type(e).__name__}: {e}", flush=True)
    con.close()


if __name__ == "__main__":
    main()
