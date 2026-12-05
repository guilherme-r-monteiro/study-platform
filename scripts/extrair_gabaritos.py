r"""Extrai o texto dos Gabaritos Comentados (Simulados Práticos) para questoes/gabaritos/GC<N>.md, sem a marca d'água de CPF.
Uso: .venv\Scripts\python.exe scripts\extrair_gabaritos.py"""
import re, sys, os
from pathlib import Path
import pymupdf
BASE = Path(__file__).resolve().parents[1]
SIM = BASE.parent / "Pilot 2027" / "Simulados"
OUT = BASE / "questoes" / "gabaritos"
CPF = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
sys.stdout.reconfigure(encoding="utf-8")
OUT.mkdir(parents=True, exist_ok=True)
n = 0
for d in sorted(p for p in SIM.iterdir() if p.is_dir() and p.name.startswith("Simulados Pr")):
    for f in sorted(list(d.glob("Gabarito Comentado*.pdf")) + list(d.glob("Gabarito_Comentado_*.pdf"))):
        num = re.findall(r"\d+", f.stem)
        if not num:
            continue
        doc = pymupdf.open(f)
        pages = []
        for i, pg in enumerate(doc):
            t = "\n".join(l for l in pg.get_text().splitlines() if not CPF.search(l) and "cpf" not in l.lower())
            pages.append(f"<!-- p.{i+1} -->\n{t.strip()}\n")
        (OUT / f"GC{int(num[0]):03d}.md").write_text(f"# Gabarito Comentado {int(num[0])}\n\n" + "\n".join(pages), encoding="utf-8")
        n += 1
print(n, "gabaritos extraídos em", OUT)
