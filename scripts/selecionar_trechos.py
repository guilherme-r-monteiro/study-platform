r"""Seleciona páginas-fonte para gerar questões e monta o "pacote" que o gerador lê.

Uso:
  .venv\Scripts\python.exe scripts\selecionar_trechos.py --n 10 --materias TUG PNA2 [--fontes ...] [--escopo novas|completo]
         [--semente 7] [--saida questoes\simulados_gerados\NNN]
--materias aceita: código da fonte (TUG), nome da matéria do catálogo (MESQUITA), ou matéria do Anexo 2-A
           (I, II, III, IV, V, VII ou parte do nome, ex. "Meteorologia").
--fontes   restringe às fontes indicadas (opcional).
A seleção distribui as N questões entre as fontes de forma equilibrada, escolhe páginas ricas em texto
(sem sumário, índice, referências), espalhadas pelo livro, e evita páginas já usadas em questoes\geradas.jsonl.
Saída: <saida>\pacote.md (texto das páginas, para o gerador) e <saida>\selecao.json.
"""
import argparse, json, random, re, sys, unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")
CAT = json.loads((BASE / "catalogo.json").read_text(encoding="utf-8"))
RUIM = re.compile(r"\b(contents|sumario|indice|index|references|bibliography|bibliografia|referencias|acknowledg|preface|prefacio|glossary)\b")


def n(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def resolve_materias(mats, fontes):
    sel = []
    for it in CAT:
        if it["codigo"] == "TPPM-PT":
            continue  # tradução não oficial: gerar sempre do original
        ok = not mats
        for m in mats or []:
            m2 = n(m)
            roman = re.fullmatch(r"(i|ii|iii|iv|v|vi|vii)", m2)
            if (m2 == n(it["codigo"]) or m2 in n(it["materia"]) or
                    (roman and n(it["materia_2A"]).startswith(m2 + " ")) or (not roman and len(m2) > 3 and m2 in n(it["materia_2A"]))):
                ok = True
        if ok and (not fontes or it["codigo"] in fontes):
            sel.append(it)
    return sel


def pages(cod):
    md = (BASE / "fontes" / f"{cod}.md").read_text(encoding="utf-8")
    parts = re.split(r"\n<!-- p\.(\d+)(?: impressa=([^ ]+))? -->\n", md)
    return [(int(parts[i]), parts[i + 1] or "", parts[i + 2]) for i in range(1, len(parts), 3)]


def boa(txt):
    t = re.sub(r"<[^>]+>|[*_#]", "", txt)
    if len(t) < 1400 or RUIM.search(n(t[:300])):
        return 0
    letras = sum(ch.isalpha() for ch in t) / len(t)
    frases = len(re.findall(r"[a-zà-ú]{3}[.;:] ", t))
    digitos = sum(ch.isdigit() for ch in t) / len(t)
    if letras < 0.7 or digitos > 0.08 or frases < 6:
        return 0
    return frases + len(t) / 400


def usados():
    f = BASE / "questoes" / "geradas.jsonl"
    u = set()
    if f.exists():
        for l in f.read_text(encoding="utf-8").splitlines():
            if l.strip():
                for t in json.loads(l).get("trechos_fonte", []):
                    u.add((t["fonte"], int(t["pdf"])))
    return u


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--materias", nargs="*")
    ap.add_argument("--fontes", nargs="*")
    ap.add_argument("--semente", type=int)
    ap.add_argument("--saida", required=True)
    ap.add_argument("--folga", type=float, default=1.5, help="páginas extras por questão (o gerador descarta as fracas)")
    a = ap.parse_args()
    rnd = random.Random(a.semente)
    fontes = resolve_materias(a.materias, a.fontes)
    if not fontes:
        sys.exit("Nenhuma fonte corresponde às matérias/fontes pedidas.")
    ja = usados()
    alvo = int(round(a.n * a.folga))
    cota = {f["codigo"]: alvo // len(fontes) for f in fontes}
    for f in rnd.sample(fontes, alvo % len(fontes)):
        cota[f["codigo"]] += 1
    escolhidas = []
    for f in fontes:
        k = cota[f["codigo"]]
        if not k:
            continue
        pg = [(p, lab, t, boa(t)) for p, lab, t in pages(f["codigo"]) if (f["codigo"], p) not in ja]
        pg = [x for x in pg if x[3] > 0]
        if not pg:
            continue
        # espalha pelo livro: divide em k faixas e sorteia uma página boa em cada (pesando pela qualidade)
        faixas = [pg[i * len(pg) // k:(i + 1) * len(pg) // k] for i in range(k)]
        for fx in faixas:
            if fx:
                p = rnd.choices(fx, weights=[x[3] for x in fx])[0]
                escolhidas.append((f, p))
    out = Path(a.saida)
    out.mkdir(parents=True, exist_ok=True)
    md = [f"# Pacote de trechos – {a.n} questões pedidas, {len(escolhidas)} páginas candidatas\n",
          "Use SÓ o texto abaixo (e a base, para conferir). Cada bloco traz a página do PDF, a página impressa e a referência.\n"]
    sel = []
    for f, (p, lab, t, _) in escolhidas:
        prox = dict((x[0], x[2]) for x in pages(f["codigo"])).get(p + 1, "")
        md.append(f"\n---\n## {f['codigo']} – PDF p.{p}{' (impressa ' + lab + ')' if lab else ''}\n"
                  f"- Obra: {f['referencia']}\n- Matéria: {f['materia']} | Anexo 2-A: {f['materia_2A']} | Idioma: {f.get('idioma')}\n\n"
                  f"{t.strip()}\n\n*(continua na p.{p + 1}:)*\n{prox.strip()[:1500]}\n")
        sel.append({"fonte": f["codigo"], "pdf": p, "impressa": lab})
    (out / "pacote.md").write_text("".join(md), encoding="utf-8")
    (out / "selecao.json").write_text(json.dumps({"n": a.n, "materias": a.materias, "fontes": [f["codigo"] for f in fontes],
                                                  "paginas": sel}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(sel)} páginas de {len({s['fonte'] for s in sel})} fontes -> {out / 'pacote.md'}")
    for s in sel:
        print(f"  {s['fonte']} p.{s['pdf']} {s['impressa']}")


if __name__ == "__main__":
    main()
