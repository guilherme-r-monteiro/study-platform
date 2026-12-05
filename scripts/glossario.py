r"""Monta traducao\glossario.csv (EN <-> PT).

Camadas:
  1. GLOSS-55: English-Portuguese Glossary of Nautical Terms (pasta 55), colunas EN | PT.
  0. termos_manuais.csv: termos adicionados à mão (piloto, revisões).
  2. GC: termos (revisados em traducao
evisao_gc.csv; "DESCARTAR" remove) que a banca escreve entre parênteses nos Gabaritos Comentados: "termo em português (english term)".
Uso: .venv\Scripts\python.exe scripts\glossario.py
Linhas com status "confirmado" no CSV existente são preservadas.
"""
import csv, re, sys, collections
from pathlib import Path
import pymupdf

BASE = Path(__file__).resolve().parents[1]
PILOT = BASE.parent
OUT = BASE / "traducao" / "glossario.csv"
COLS = ["termo_en", "termo_pt", "variantes", "area", "fonte", "exemplo", "status"]
sys.stdout.reconfigure(encoding="utf-8")


def norm(s):
    return re.sub(r"\s+", " ", s).strip(" ,;.")


def glossary55():
    f = next((PILOT / "Pilot 2027").glob("Bibliografia Sugerida 2407*/55 - Publica*/English-Portuguese-Glossary-Nautical-Terms.pdf"))
    rows, last = [], None
    for pno, page in enumerate(pymupdf.open(f)):
        if pno < 3:
            continue
        swap = pno >= 40  # a partir da p.41 o glossário é Português -> Inglês
        lines = collections.defaultdict(lambda: ["", ""])
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    if not s["text"].strip() or s["size"] < 9 and s["text"].strip().isdigit():
                        continue
                    y = round(l["bbox"][1] / 3)
                    lines[y][0 if s["bbox"][0] < 300 else 1] += s["text"]
        for y in sorted(lines):
            en, pt = norm(lines[y][0]), norm(lines[y][1])
            if swap:
                if re.fullmatch(r"[A-Z]", en) or en.startswith(("Nautical Terms", "Translated")):
                    continue
                en, pt = pt, en
            if re.fullmatch(r"\d+|[A-Z]", en) and not pt:
                continue
            if en.lower().startswith("see:") and last:
                last["variantes"] = en[4:].strip()
                if pt:
                    last["termo_pt"] = (last["termo_pt"] + " " + pt).strip()
                continue
            if en and pt:
                last = {"termo_en": en, "termo_pt": pt, "fonte": "GLOSS-55"}
                rows.append(last)
            elif en and not pt:
                last = {"termo_en": en, "termo_pt": "", "fonte": "GLOSS-55"}
                rows.append(last)
            elif pt and last:
                last["termo_pt"] = (last["termo_pt"] + " " + pt).strip()
    out = []
    for r in rows:
        if r["termo_pt"]:
            r["termo_pt"] = re.sub(r"\s+\d+$", "", r["termo_pt"].replace(" or ", "; "))
            out.append(r)
    return out


STOP_EN = {"the", "a", "an", "of", "to", "and", "or", "in", "on", "for", "with", "by", "when", "is"}
EN_WORD = re.compile(r"^[A-Za-z][A-Za-z'-]*$")
PT_HINT = re.compile(r"[ãõçáéíóúâêôà]|\b(de|do|da|dos|das|que|não|para|com|por|uma|um|em|ao)\b", re.I)


EN_SRC = ["TPPM", "TUG", "PSH1", "PNA2", "SOLAS", "MAS", "PPORT", "PIANC-CH", "BPG", "SRF", "MET-PIANC", "MARPOL-VI"]
PT_SRC = ["TPPM-PT", "MD35", "NCA3", "PND", "METNOC", "ECONOM", "DPM", "MN21", "ONDAS", "ER", "N511", "N501"]


def vocab(codes):
    c = collections.Counter()
    for cod in codes:
        f = BASE / "fontes" / f"{cod}.md"
        if f.exists():
            c.update(w.lower() for w in re.findall(r"[A-Za-zÀ-ú'-]+", f.read_text(encoding="utf-8")))
    return c


def is_english(term, ven, vpt):
    tot_en, tot_pt = sum(ven.values()), sum(vpt.values())
    for w in term.lower().split():
        fe, fp = ven[w] / tot_en, vpt[w] / tot_pt
        if ven[w] < 2 or fp > fe:
            return False
    return True


def gabaritos():
    ven, vpt = vocab(EN_SRC), vocab(PT_SRC)
    pat = re.compile(r"([A-Za-zÀ-ú][A-Za-zÀ-ú -]{2,60}?)\s\(([A-Za-z][A-Za-z' -]{2,45})\)")
    found = collections.defaultdict(lambda: {"n": 0, "ex": "", "src": set()})
    for f in sorted((BASE / "questoes" / "gabaritos").glob("GC*.md")):
        for line in f.read_text(encoding="utf-8").splitlines():
            for m in pat.finditer(line):
                pt_ctx, en = m.group(1), norm(m.group(2))
                words = en.split()
                if not (1 <= len(words) <= 5) or not all(EN_WORD.match(w) for w in words):
                    continue
                if PT_HINT.search(en) or en.isupper() or words[0].lower() in STOP_EN and len(words) == 1:
                    continue
                if not PT_HINT.search(pt_ctx) or not is_english(en, ven, vpt):
                    continue
                # termo PT = últimas palavras do contexto (mesmo nº de palavras do EN, +1 para preposições)
                ptw = pt_ctx.split()
                k = min(len(ptw), len(words) + sum(1 for w in ptw[-(len(words) + 2):] if w.lower() in ("de", "do", "da", "a", "o", "em")))
                pt = norm(" ".join(ptw[-max(1, k):]))
                key = (en.lower(), pt.lower())
                found[key]["n"] += 1
                found[key]["src"].add(f.stem)
                found[key]["en"], found[key]["pt"] = en, pt
                if not found[key]["ex"]:
                    found[key]["ex"] = norm(line)[:200]
    rev_f = BASE / "traducao" / "revisao_gc.csv"
    rev = {r["termo_en"].lower(): r["termo_pt"] for r in csv.DictReader(rev_f.open(encoding="utf-8"))} if rev_f.exists() else {}
    out = {}
    for v in found.values():
        en = v["en"]
        pt, status = rev.get(en.lower(), v["pt"]), "revisado (IA)" if en.lower() in rev else "extraído"
        if pt == "DESCARTAR":
            continue
        k = (en.lower(), pt.lower())
        if k in out:
            out[k]["fonte"] += "," + ",".join(sorted(v["src"]))
            continue
        out[k] = {"termo_en": en, "termo_pt": pt, "fonte": "GC:" + ",".join(sorted(v["src"])[:5]), "exemplo": v["ex"], "status": status}
    return list(out.values())


def main():
    keep = {}
    if OUT.exists():
        for r in csv.DictReader(OUT.open(encoding="utf-8-sig")):
            if r.get("status") == "confirmado":
                keep[(r["termo_en"].lower(), r["termo_pt"].lower())] = r
    rows = list(keep.values())
    man_f = BASE / "traducao" / "termos_manuais.csv"
    manuais = list(csv.DictReader(man_f.open(encoding="utf-8"))) if man_f.exists() else []
    sobrepoe = {r["termo_en"].lower() for r in manuais}  # termo manual substitui o do glossário genérico
    for r in manuais + [x for x in glossary55() if x["termo_en"].lower() not in sobrepoe] + gabaritos():
        k = (r["termo_en"].lower(), r["termo_pt"].lower())
        if k in keep:
            continue
        keep[k] = r
        rows.append({c: r.get(c, "") for c in COLS} | {"status": r.get("status") or "extraído"})
    rows.sort(key=lambda r: (r["termo_en"].lower(), r["fonte"]))
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, COLS)
        w.writeheader()
        w.writerows(rows)
    c = collections.Counter(r["fonte"].split(":")[0] for r in rows)
    print(f"{len(rows)} pares -> {OUT}  {dict(c)}")


if __name__ == "__main__":
    main()
