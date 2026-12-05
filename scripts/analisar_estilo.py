r"""Mede o estilo das questões dos Gabaritos Comentados (questoes\teste\questoes.jsonl) para o guia de estilo da F4.
Uso: .venv\Scripts\python.exe scripts\analisar_estilo.py
"""
import collections, json, re, statistics, sys, unicodedata
from pathlib import Path
BASE = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")
qs = [json.loads(l) for l in (BASE / "questoes" / "teste" / "questoes.jsonl").open(encoding="utf-8")]


def n(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def stem(e):
    """Enunciado sem as alternativas (corta na 1ª alternativa '(a)' ou nas linhas finais curtas)."""
    m = re.search(r"\n\s*\(?a\)\s", e)
    return e[:m.start()] if m else e


def tipo(e):
    t = n(stem(e))
    if re.search(r"\b(lacuna|preench|blank|fills?)\b", t): return "lacunas"
    if re.search(r"\(\s*\)\s|\bv\s*/\s*f\b|verdadeir[ao]s? \(v\)|true \(t\)|\(t\) or \(f\)|sequencia correta", t): return "V/F"
    if re.search(r"(^|\n)\s*(i|ii|iii)\s*[-–).]", t) and re.search(r"\b(apenas|somente|only|estao corretas|are correct|are true)\b", n(e)): return "afirmativas I–V"
    if re.search(r"\b(ordem|sequencia|order|associe|relacione|correspond(a|e)m?|match)\b", t): return "ordenação/associação"
    if re.search(r"\b(calcul|quanto vale|determine o valor|qual (sera|e) o valor|how much|how many)\b", t) or len(re.findall(r"\d+[.,]?\d*\s?(nos|knots|m\b|metros|graus|°|t\b|kn)", t)) >= 2: return "cálculo"
    if re.search(r"\b(incorret|errad|wrong|false|falsa|nao corresponde|nao e|exceto|except|not correct|incorrect)", t): return "assinale a INCORRETA"
    return "assinale a correta"


tipos, letras, ingles, cita, cenario, tam = collections.Counter(), collections.Counter(), 0, 0, 0, []
por_obra = collections.defaultdict(collections.Counter)
for q in qs:
    e = q["enunciado"]; s = stem(e); ns = n(s)
    tp = tipo(e); tipos[tp] += 1; letras[q["gabarito"]] += 1
    por_obra[q["codigo"] if not q["codigo"].endswith("*") else "fora da base"][tp] += 1
    w = re.findall(r"[a-z]+", ns)
    ingles += sum(x in ("the", "of", "according", "which", "following") for x in w) > sum(x in ("de", "que", "o", "a", "acordo") for x in w)
    cita += bool(re.search(r"de acordo com|segundo o|conforme|according to|baseado n", ns))
    cenario += bool(re.search(r"\bpratico\b|\bcomandante\b|\bnavio [A-Z\"“]|\bo navio\b|\bum navio\b", s))
    tam.append(len(s))
N = len(qs)
pct = lambda x: f"{100 * x / N:.0f}%"
print(f"Questões: {N}\n\nTipos:")
for k, v in tipos.most_common(): print(f"  {k}: {v} ({pct(v)})")
print("\nLetra do gabarito:", ", ".join(f"{k} {pct(v)}" for k, v in sorted(letras.items())))
print(f"Enunciado em inglês: {ingles} ({pct(ingles)})")
print(f"Cita a obra no enunciado ('De acordo com…'): {cita} ({pct(cita)})")
print(f"Cenário com prático/comandante/navio: {cenario} ({pct(cenario)})")
print(f"Tamanho do enunciado (sem alternativas): mediana {statistics.median(tam):.0f} caracteres; p90 {sorted(tam)[int(.9*N)]}")
print("\nTipos nas obras da base:")
for c in ("PNA2", "TUG", "NCA3", "A960"):
    t = sum(por_obra[c].values()); print(f"  {c} ({t}):", ", ".join(f"{k} {100*v/t:.0f}%" for k, v in por_obra[c].most_common(4)))
