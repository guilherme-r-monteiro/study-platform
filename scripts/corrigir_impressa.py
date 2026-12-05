r"""Corrige a página impressa ("impressa=") nos marcadores de fontes\COD.md quando o deslocamento PDF→impressa
não é constante (páginas de figura/branco inseridas fazem o deslocamento "saltar" ao longo do livro).

Para cada página procura um número isolado nas 2 primeiras/últimas linhas (cabeçalho/rodapé). Um deslocamento só
é aceito quando outra detecção a até 6 páginas confirma o mesmo valor. Cada página recebe o deslocamento da
detecção aceita mais próxima anterior (ou posterior, no início do livro); a página com detecção própria que bate com
um deslocamento aceito vizinho usa a sua. Só mexe em fontes de numeração simples (não em capítulo-página).

Uso: .venv\Scripts\python.exe scripts\corrigir_impressa.py [COD ...] [--aplicar]
     sem --aplicar só mostra o que mudaria. Depois de aplicar: scripts\reindex_md.py COD (refaz o índice).
"""
import re, sys, glob
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
MARC = re.compile(r"<!-- p\.(\d+)(?: impressa=(\S+))? -->")


def detectar(txt, p):
    linhas = [l.strip().strip("*_ ").strip() for l in txt.strip().split("\n") if l.strip()]
    offs = []
    for l in linhas[:2] + linhas[-2:]:
        if re.fullmatch(r"\d{1,4}", l) and -80 < int(l) - p < 80:
            offs.append(int(l) - p)
    return offs


def corrigir(cod, aplicar):
    f = BASE / "fontes" / f"{cod}.md"
    s = f.read_text(encoding="utf-8")
    ms = list(MARC.finditer(s))
    if not ms:
        return 0
    labs = [m.group(2) for m in ms]
    if any(l and not l.isdigit() for l in labs) or not any(labs):
        return 0  # capítulo-página ou sem rótulo: não mexe
    pags = [int(m.group(1)) for m in ms]
    txts = [s[m.end():(ms[i + 1].start() if i + 1 < len(ms) else len(s))] for i, m in enumerate(ms)]
    det = {p: detectar(t, p) for p, t in zip(pags, txts)}
    aceitos = []  # (pagina, offset)
    for p in pags:
        for o in det[p]:
            if any(o in det.get(q, []) for q in range(p - 6, p + 7) if q != p):
                aceitos.append((p, o))
                break
    if len(aceitos) < 3:
        return 0
    novos = []
    for p, lab_ant in zip(pags, labs):
        ant = [a for a in aceitos if a[0] <= p]
        pos = [a for a in aceitos if a[0] > p]
        o = ant[-1][1] if ant else pos[0][1]
        viz = {a[1] for a in (ant[-1:] + pos[:1])}
        proprio = [d for d in det[p] if d in viz]
        if proprio:
            o = proprio[0]
        n = p + o
        if lab_ant is None and not proprio:
            novos.append(None)  # pré-textuais (sumário em romanos etc.): não inventa número
            continue
        novos.append(str(n) if n >= 1 else None)
    mud = [(p, a, b) for p, a, b in zip(pags, labs, novos) if a != b]
    if not mud:
        return 0
    print(f"{cod}: {len(mud)} de {len(pags)} páginas mudam; ex.: " +
          ", ".join(f"p.{p} {a}→{b}" for p, a, b in mud[:: max(1, len(mud) // 8)][:8]))
    if aplicar:
        out, ult = [], 0
        for m, b in zip(ms, novos):
            out.append(s[ult:m.start()])
            out.append(f"<!-- p.{m.group(1)} impressa={b} -->" if b else f"<!-- p.{m.group(1)} -->")
            ult = m.end()
        out.append(s[ult:])
        f.write_text("".join(out), encoding="utf-8")
    return len(mud)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    aplicar = "--aplicar" in sys.argv
    cods = [a for a in sys.argv[1:] if not a.startswith("--")] or \
        sorted(Path(x).stem for x in glob.glob(str(BASE / "fontes" / "*.md")))
    tot = sum(corrigir(c, aplicar) for c in cods)
    print(f"{'Aplicado' if aplicar else 'Simulação'}: {tot} rótulos.")


if __name__ == "__main__":
    main()
