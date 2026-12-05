r"""Alinha frases PT <-> EN (modelo multilíngue local) -> traducao\pares_frases.csv (uso local; contém trechos de obras).

(Testado também nos Gabaritos Comentados: só 9 pares, e ruins, porque os comentários não trazem o trecho em
inglês ao lado da tradução frase a frase. A contribuição da banca fica no glossário, em scripts\glossario.py.)
- TPPM: página N do original x página N da tradução (TPPM-PT).
Pares com similaridade >= LIMIAR e melhor par mútuo.
Uso: .venv\Scripts\python.exe scripts\alinhar_frases.py
"""
import csv, re, sys
from pathlib import Path
import numpy as np
import truststore
truststore.inject_into_ssl()
from fastembed import TextEmbedding

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "traducao" / "pares_frases.csv"
LIMIAR = 0.80
EN_SW = set("the of and to is in that it for with as are be by this on an at which from or can when its".split())
PT_SW = set("o a os as de do da dos das que e é em no na um uma para com por se não ao pelo pela".split())
sys.stdout.reconfigure(encoding="utf-8")
emb = TextEmbedding("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", cache_dir=str(BASE / "indice" / "modelos"))


def lang(s):
    w = re.findall(r"[a-zà-ú]+", s.lower())
    e, p = sum(x in EN_SW for x in w), sum(x in PT_SW for x in w)
    return "en" if e >= 2 and e > 1.5 * p else "pt" if p >= 2 and p > 1.5 * e else ""


def sentences(text):
    text = re.sub(r"\s+", " ", text)
    return [s.strip(" “”\"") for s in re.split(r"(?<=[.;!?])\s+(?=[A-ZÀ-Ú(“\"])", text) if 40 <= len(s) <= 400]


def vec(ss):
    v = np.array(list(emb.embed(ss, batch_size=64)), dtype=np.float32)
    return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)


def align(pt, en):
    if not pt or not en:
        return []
    S = vec(pt) @ vec(en).T
    out = []
    for i in range(len(pt)):
        j = int(S[i].argmax())
        if S[i, j] >= LIMIAR and int(S[:, j].argmax()) == i:
            out.append((pt[i], en[j], float(S[i, j])))
    return out


rows = []
def pages(cod):
    md = (BASE / "fontes" / f"{cod}.md").read_text(encoding="utf-8")
    parts = re.split(r"\n<!-- p\.(\d+)[^>]*-->\n", md)
    return {int(parts[i]): parts[i + 1] for i in range(1, len(parts), 2)}

en_p, pt_p = pages("TPPM"), pages("TPPM-PT")
for n in sorted(en_p):
    for a, b, sc in align([s for s in sentences(pt_p.get(n, "")) if lang(s) == "pt"],
                          [s for s in sentences(en_p[n]) if lang(s) == "en"]):
        rows.append({"fonte": f"TPPM p.{n}", "pt": a, "en": b, "sim": f"{sc:.2f}"})
with OUT.open("w", encoding="utf-8-sig", newline="") as fh:
    w = csv.DictWriter(fh, ["fonte", "pt", "en", "sim"])
    w.writeheader()
    w.writerows(rows)
print(len(rows), "pares ->", OUT)
