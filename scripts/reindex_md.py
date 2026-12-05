"""Reindexa uma fonte a partir do fontes/<COD>.md já extraído (sem refazer extração/OCR).

Uso: .venv\\Scripts\\python.exe scripts\\reindex_md.py COD [COD ...] [--separar-palavras]
--separar-palavras: separa palavras coladas pelo OCR em textos em inglês ("mooringequipment" -> "mooring equipment").
"""
import argparse, json, re, sqlite3, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
from ingest import BASE, DB, EMB_MODEL, chunks

MARK = re.compile(r"\n<!-- p\.(\d+)(?: impressa=([^ ]+))? -->\n")


def split_glued(text):
    import wordninja
    def fix(m):
        w = m.group()
        parts = wordninja.split(w)
        return " ".join(parts) if len(parts) > 1 and all(len(p) > 1 or p.lower() in "ai" for p in parts) else w
    text = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[:;,.])(?=[A-Za-z])|(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z]{3})", " ", text)
    return re.sub(r"[A-Za-z]{9,}", fix, text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("codigos", nargs="+")
    ap.add_argument("--separar-palavras", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from fastembed import TextEmbedding
    emb = TextEmbedding(EMB_MODEL, cache_dir=str(BASE / "indice" / "modelos"))
    con = sqlite3.connect(DB)
    for cod in a.codigos:
        f = BASE / "fontes" / f"{cod}.md"
        md = f.read_text(encoding="utf-8")
        parts = MARK.split(md)
        head, body = parts[0], parts[1:]
        out, rows = [head], []
        for i in range(0, len(body), 3):
            pg, lab, txt = int(body[i]), body[i + 1] or "", body[i + 2]
            if a.separar_palavras:
                txt = split_glued(txt)
            out.append(f"\n<!-- p.{pg}{' impressa=' + lab if lab else ''} -->\n{txt}")
            rows += [(cod, pg, lab, c) for c in chunks(txt) if len(c) > 60]
        f.write_text("".join(out), encoding="utf-8")
        con.execute("DELETE FROM trechos_fts WHERE rowid IN (SELECT id FROM trechos WHERE codigo=?)", (cod,))
        con.execute("DELETE FROM trechos WHERE codigo=?", (cod,))
        for r, v in zip(rows, emb.embed([r[3] for r in rows], batch_size=64)):
            v = np.asarray(v, dtype=np.float32); v /= np.linalg.norm(v) + 1e-9
            cur = con.execute("INSERT INTO trechos(codigo,pagina,rotulo,texto,vetor) VALUES(?,?,?,?,?)", (*r, v.tobytes()))
            con.execute("INSERT INTO trechos_fts(rowid,texto) VALUES(?,?)", (cur.lastrowid, r[3]))
        q = json.loads(con.execute("SELECT qualidade FROM fontes WHERE codigo=?", (cod,)).fetchone()[0])
        q["trechos"] = len(rows)
        if a.separar_palavras:
            q["pos_ocr"] = "palavras coladas separadas (wordninja)"
        con.execute("UPDATE fontes SET qualidade=? WHERE codigo=?", (json.dumps(q, ensure_ascii=False), cod))
        con.commit()
        print(f"{cod}: reindexado, {len(rows)} trechos")


if __name__ == "__main__":
    main()
