r"""Valida questões geradas (contrato em questoes\estilo_da_banca.md, seção 5).

Confere: campos obrigatórios, 5 alternativas distintas, gabarito a–e, comentário e distrator para cada alternativa,
fonte no catálogo, e **cada trecho_fonte existe na página indicada** (±1 pág.). Em lote (simulado), confere também
a distribuição de letras (nunca 4 iguais seguidas) e trechos repetidos entre questões.
Uso: .venv\Scripts\python.exe scripts\validar_questoes.py arquivo.json|arquivo.jsonl
Saída: lista de problemas por questão; código de saída 1 se houver erro.
"""
import json, re, sys, unicodedata
from difflib import SequenceMatcher
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
CAT = {c["codigo"]: c for c in json.loads((BASE / "catalogo.json").read_text(encoding="utf-8"))}
TIPOS = {"assinale a correta", "assinale a INCORRETA", "afirmativas I–V", "V/F", "ordenação/associação", "lacunas", "cálculo"}
OBRIG = ["id", "materia", "tipo", "enunciado", "alternativas", "gabarito", "comentario", "distratores", "referencia",
         "fonte", "paginas", "trechos_fonte", "verificacao"]
_PAGES = {}


def n(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", "".join(c for c in s if unicodedata.category(c) != "Mn"))).strip()


def page(cod, p):
    if cod not in _PAGES:
        f = BASE / "fontes" / f"{cod}.md"
        parts = re.split(r"\n<!-- p\.(\d+)[^>]*-->\n", f.read_text(encoding="utf-8")) if f.exists() else []
        _PAGES[cod] = {int(parts[i]): n(parts[i + 1]) for i in range(1, len(parts), 2)}
    return _PAGES[cod].get(p, "")


def trecho_ok(cod, pdf, texto):
    frags = [n(f) for f in re.split(r"\.\.\.|…", texto) if len(n(f).split()) >= 3]
    if not frags:
        return False
    for fr in frags:
        achou = False
        for p in (pdf - 1, pdf, pdf + 1):
            t = page(cod, p)
            if fr in t:
                achou = True
                break
            w = len(fr)
            if any(SequenceMatcher(None, t[i:i + w], fr, autojunk=False).ratio() >= 0.85
                   for i in range(0, max(1, len(t) - w), max(1, w // 4))):
                achou = True
                break
        if not achou:
            return False
    return True


def validar(q):
    err = [f"falta o campo '{c}'" for c in OBRIG if c not in q]
    if err:
        return err
    if q["tipo"] not in TIPOS:
        err.append(f"tipo desconhecido: {q['tipo']}")
    alts = q["alternativas"]
    if sorted(alts) != list("abcde"):
        err.append("alternativas devem ser exatamente a–e")
    if len({n(v) for v in alts.values()}) < len(alts):
        err.append("há alternativas repetidas")
    g = str(q["gabarito"]).lower()
    if g not in "abcde" or len(g) != 1:
        err.append(f"gabarito inválido: {q['gabarito']}")
    if sorted(q["comentario"]) != list("abcde"):
        err.append("comentário deve cobrir a–e")
    else:
        for k, v in q["comentario"].items():
            esperado = "CORRETA" if k == g else "INCORRETA"
            if q["tipo"] == "assinale a INCORRETA":
                esperado = None  # a resposta é a alternativa INCORRETA; o comentário diz o que cada uma afirma
            if esperado and not v.strip().upper().startswith(esperado):
                err.append(f"comentário ({k}) deveria começar com {esperado}")
    if q["tipo"] == "assinale a INCORRETA":
        if g not in q["distratores"]:
            err.append("na INCORRETA, 'distratores' deve explicar a troca feita na alternativa-resposta")
    elif set(q["distratores"]) != set("abcde") - {g}:
        err.append("distratores deve ter uma entrada para cada alternativa errada")
    if q["tipo"] in ("afirmativas I–V", "V/F") and not q.get("afirmativas"):
        err.append("tipo com afirmativas sem o campo 'afirmativas'")
    if q["fonte"] not in CAT:
        err.append(f"fonte fora do catálogo: {q['fonte']}")
    if not q["trechos_fonte"]:
        err.append("sem trechos_fonte")
    for t in q["trechos_fonte"]:
        if t.get("fonte") not in CAT:
            err.append(f"trecho com fonte fora do catálogo: {t.get('fonte')}")
        elif not trecho_ok(t["fonte"], int(t["pdf"]), t["texto"]):
            err.append(f"trecho não encontrado em {t['fonte']} PDF p.{t['pdf']}: “{t['texto'][:70]}…”")
    if len(q["enunciado"]) < 60:
        err.append("enunciado curto demais")
    return err


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    f = Path(sys.argv[1])
    txt = f.read_text(encoding="utf-8")
    qs = [json.loads(l) for l in txt.splitlines() if l.strip()] if f.suffix == ".jsonl" else json.loads(txt)
    if isinstance(qs, dict):
        qs = qs.get("questoes", [qs])
    total = 0
    for q in qs:
        e = validar(q)
        total += len(e)
        print(f"{q.get('id', '?')}: {'OK' if not e else ''}")
        for x in e:
            print("   -", x)
    if len(qs) > 1:
        letras = "".join(str(q.get("gabarito", "?")).lower() for q in qs)
        if re.search(r"(.)\1\1\1", letras):
            print("Lote: 4 ou mais gabaritos iguais seguidos:", letras); total += 1
        vistos = {}
        for q in qs:
            for t in q.get("trechos_fonte", []):
                k = (t.get("fonte"), t.get("pdf"))
                if k in vistos and vistos[k] != q["id"]:
                    print(f"Lote: {q['id']} e {vistos[k]} usam a mesma página {k}")
                vistos[k] = q["id"]
        print("Letras:", {c: letras.count(c) for c in "abcde"})
    print("\nSem erros." if not total else f"\n{total} problema(s).")
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
