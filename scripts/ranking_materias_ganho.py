"""Ranking das MATÉRIAS (livros) pelo ganho de pontos por simulado que estudar cada uma pode dar.

Base: questões do curso (SP) dos simulados 214 a 223 (10 simulados de 70 questões), com peso linear por recência
(214 vale 1 … 223 vale 10) no desempenho.

Por livro:
- Questões por simulado = nº de questões ÷ 10.
- Desempenho ponderado (recência), suavizado para o seu geral com K = 2 questões, para poucas questões não decidirem.
- Meta = 90% de acerto (o que você já faz nas matérias que domina). Ganho possível = questões/simulado × (meta − desempenho).
- O ganho se divide pelo % do texto das questões já gravado (azul ∪ ouvido ∪ gravado no leitor):
  - "fixar o gravado" = parte do ganho em conteúdo já gravado (revisão, cards);
  - "gravar o que falta" = parte em conteúdo ainda sem gravação.
- Texto a gravar = caracteres ainda não gravados das seções ligadas às questões do livro (pelo número do item ou pela
  busca da base). Ganho por 10 mil caracteres = rendimento de gravar.
Ordem: ganho possível decrescente.

Uso:  .venv\\Scripts\\python.exe scripts\\ranking_materias_ganho.py [saida.xlsx]
"""
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pscpp import config, desempenho  # noqa: E402
from ranking_gravar_itens import NIVEIS, numeros, secoes_numeradas  # noqa: E402

DESDE, ATE, META, K = 214, 223, 0.90, 2


def main(saida):
    con = sqlite3.connect(f"file:{config.DB}?mode=ro", uri=True)
    qs = {r[0]: r for r in con.execute(f"""SELECT id, obra, secao, simulado, referencia FROM questao WHERE origem = 'SP'
            AND simulado BETWEEN {DESDE} AND {ATE} AND id NOT IN (SELECT questao FROM questao_invalida)""")}
    resp = defaultdict(list)
    for qid, ac in con.execute(f"""SELECT r.questao, r.acerto FROM resposta r JOIN questao q ON q.id = r.questao
                                   WHERE q.origem = 'SP' {desempenho.DE_SIMULADO}"""):
        if qid in qs:
            resp[qid].append(ac or 0.0)
    nsim = len({q[3] for q in qs.values()})
    tc, to = defaultdict(set), defaultdict(set)
    for o, c, tp in con.execute("SELECT obra, capitulo, tipo FROM giro_topico WHERE obra IS NOT NULL AND tipo IS NOT NULL"):
        tc[(o, c)].add(tp)
        to[o].add(tp)
    numsec = secoes_numeradas(con)
    qsec = defaultdict(list)
    for q, s in con.execute("SELECT questao, secao FROM questao_secao"):
        qsec[q].append(s)
    sec = {i: (o, c or 0, g or 0) for i, o, c, g in con.execute("SELECT id, obra, chars, gravado FROM biblio_secao")}

    def secoes(q):
        qid, obra, cap, sim, ref = q
        ss = []
        for it in dict.fromkeys(n[:NIVEIS] for n in numeros(ref)):
            ss += [s for n, s in numsec.get(obra, []) if n and n[:len(it)] == it]
        return set(ss or [s for s in qsec.get(qid, []) if sec[s][0] == obra])

    por = defaultdict(list)
    for qid, q in qs.items():
        if resp.get(qid) and q[1]:
            por[q[1]].append(q)
    w = {qid: q[3] - DESDE + 1 for qid, q in qs.items()}
    sw = sum(w[i] * len(resp[i]) for i in resp)
    p_geral = sum(w[i] * a for i in resp for a in resp[i]) / sw
    Kw = K * sum(w.values()) / len(w)
    linhas = []
    for obra, lq in por.items():
        sw = sum(w[q[0]] * len(resp[q[0]]) for q in lq)
        sa = sum(w[q[0]] * a for q in lq for a in resp[q[0]])
        d = (sa + Kw * p_geral) / (sw + Kw)
        bruto = sum(a for q in lq for a in resp[q[0]]) / sum(len(resp[q[0]]) for q in lq)
        gs, todas = [], set()
        for q in lq:
            ss = secoes(q)
            todas |= ss
            tot = sum(sec[s][1] for s in ss)
            gs.append(sum(sec[s][2] for s in ss) / tot if tot else 0.0)
        g = sum(gs) / len(gs)
        n = len(lq) / nsim
        ganho = n * max(0.0, META - d)
        falta = sum(max(0, sec[s][1] - sec[s][2]) for s in todas)
        tipos = to.get(obra, set())
        linhas.append({
            "livro": desempenho.obra_nome(obra) or obra, "obra": obra,
            "tipo": "—" if not tipos else (next(iter(tipos)) if len(tipos) == 1 else "Nova e Antiga"),
            "n": n, "d": d, "bruto": bruto, "g": g, "ganho": ganho, "fixar": ganho * g, "gravar": ganho * (1 - g),
            "falta": falta, "texto_base": "sem texto na base" if not todas else "",
            "rend": (ganho * (1 - g)) / (falta / 10000) if falta else None, "questoes": len(lq)})
    linhas.sort(key=lambda x: -x["ganho"])
    escrever(linhas, saida, nsim)
    return linhas


def escrever(linhas, saida, nsim):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    ws = wb.active
    ws.title = "Matérias"
    cab = ["#", "Livro", "Matéria Nova / Antiga", f"Questões ({nsim} simulados)", "Questões por simulado",
           "Desempenho ponderado", "Acerto simples", "% do conteúdo já gravado",
           f"Ganho possível (pontos/simulado, meta {META:.0%})", "  ganho ao fixar o gravado", "  ganho ao gravar o que falta",
           "Texto a gravar (mil caracteres)", "Ganho ao gravar por 10 mil caracteres", "Obs."]
    ws.append(cab)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="0F2440")
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for i, lg in enumerate([5, 36, 14, 10, 10, 11, 9, 11, 13, 11, 11, 12, 12, 16], 1):
        ws.column_dimensions[get_column_letter(i)].width = lg
    ws.freeze_panes = "C2"
    for i, x in enumerate(linhas, 1):
        ws.append([i, x["livro"], x["tipo"], x["questoes"], x["n"], x["d"], x["bruto"], x["g"], x["ganho"], x["fixar"],
                   x["gravar"], x["falta"] / 1000, x["rend"], x["texto_base"]])
    for row in ws.iter_rows(min_row=2):
        for idx in (5, 6, 7):
            row[idx].number_format = "0%"
        for idx in (4, 8, 9, 10, 12):
            row[idx].number_format = "0.00"
        row[11].number_format = "0"
    tot = len(linhas) + 1
    ws.append(["", "TOTAL", "", f"=SUM(D2:D{tot})", f"=SUM(E2:E{tot})", "", "", "", f"=SUM(I2:I{tot})",
               f"=SUM(J2:J{tot})", f"=SUM(K2:K{tot})", f"=SUM(L2:L{tot})"])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    for idx in (8, 9, 10):
        ws.cell(ws.max_row, idx + 1).number_format = "0.0"
    ws.auto_filter.ref = f"A1:N{tot}"
    nota = wb.create_sheet("Como ler")
    for l in (__doc__ or "").strip().splitlines():
        nota.append([l])
    nota.column_dimensions["A"].width = 120
    wb.save(saida)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    saida = Path(args[0] if args else Path.home() / "ArquivosMarcelo" / "Claude" / "Ranking_Materias_Ganho.xlsx")
    ls = main(saida)
    print(f"{len(ls)} livros → {saida}; ganho total {sum(x['ganho'] for x in ls):.1f} pontos/simulado")
    ac = 0
    for i, x in enumerate(ls[:30], 1):
        ac += x["ganho"]
        print(f"{i:2d} {x['livro'][:34]:34} {x['tipo'][-6:]:6} q/sim={x['n']:4.1f} D={x['d']:4.0%} bruto={x['bruto']:4.0%} "
              f"grav={x['g']:4.0%} ganho={x['ganho']:4.2f} (fixar {x['fixar']:4.2f} gravar {x['gravar']:4.2f}) acum={ac:4.1f} "
              f"falta={x['falta']/1000:5.0f}k rend={x['rend'] or 0:5.2f}")
