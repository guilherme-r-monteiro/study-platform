r"""Exporta um simulado gerado (questoes.json) para Markdown: caderno de questões e gabarito comentado.
Prévia de leitura até o PDF (F5) existir. Uso: .venv\Scripts\python.exe scripts\exportar_md.py questoes\simulados_gerados\001
"""
import json, re, sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
pasta = Path(sys.argv[1])
qs = json.loads((pasta / "questoes.json").read_text(encoding="utf-8"))
num = pasta.name
cad = [f"# Simulado IA nº {num} – Caderno de Questões\n\n*Gerado por IA a partir da bibliografia indexada na Base PSCPP; verificado por um segundo agente. Não é material do curso.*\n"]
gab = [f"# Simulado IA nº {num} – Gabarito Comentado\n"]
for i, q in enumerate(qs, 1):
    materia = re.sub(r"\s*\(.*\)", "", q["materia"])
    bloco = [f"\n**QUESTÃO {i}** — *{materia}*\n\n{q['enunciado']}\n"]
    if q.get("afirmativas"):
        bloco.append("\n" + "\n".join(f"{a}  " for a in q["afirmativas"]) + "\n")
    bloco.append("\n" + "\n".join(f"({k}) {q['alternativas'][k]}  " for k in "abcde") + "\n")
    cad += bloco
    gab += bloco
    gab.append(f"\n**Gabarito: Alternativa {q['gabarito'].upper()}.**  \n**Comentário/Referência:** {q['referencia']}\n\n")
    gab += [f"- ({k}) *{q['comentario'][k]}*\n" for k in "abcde"]
    gab.append(f"\n> {q['trechos_fonte'][0]['texto']}  \n> — {q['trechos_fonte'][0]['fonte']}, PDF p.{q['trechos_fonte'][0]['pdf']}\n\n"
               f"Associação ao conteúdo programático do PSCPP: {q.get('materia_2A', '')}. "
               f"Verificação: {q['verificacao']['status']}.\n\n---\n")
(pasta / f"Simulado_IA_{num}_caderno.md").write_text("".join(cad), encoding="utf-8")
(pasta / f"Simulado_IA_{num}_gabarito.md").write_text("".join(gab), encoding="utf-8")
print("ok:", pasta)
