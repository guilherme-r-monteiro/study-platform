"""Ranking dos tópicos de Matéria Nova para (re)gravar, do pior desempenho para o melhor.

Colunas (uma linha por tópico "Matéria Nova" da planilha de giros):
  1. Matéria: nome da obra.
  2. Capítulo / item / subitem: título do tópico, sem o prefixo da obra.
  3. Questões nos simulados práticos: questões do curso (SP) do capítulo do tópico (classificação por agentes,
     q.obra + q.secao) que caem neste item. O item é decidido por semelhança de texto: a questão (enunciado +
     referência do gabarito) vai para o tópico do mesmo capítulo cujo título + gravação transcrita mais se parece
     com ela. Questão de capítulo com um só tópico vai direto.
  4. % gravado: fração do texto do item já gravada, a mesma medida da Matriz (azul no PowerPoint ∪ ouvido na
     transcrição). Texto do item = a seção da bibliografia cujo título bate com o item; sem ela, as seções para onde
     a gravação do tópico aponta ("Base do %"). Coluna extra: só o que a gravação DO tópico (nº no nome do arquivo,
     pasta do tópico) cobre, pela transcrição; gravação não transcrita ainda não conta.
  5. Índice de performance: acerto nas respostas de simulado dessas questões, suavizado em degraus para não deixar
     uma questão só decidir (K = 2 respostas fictícias): índice = (acertos + 2·ref_cap) / (respostas + 2), com
     ref_cap = acerto do capítulo suavizado para o da obra, e este para o seu acerto geral. Sem questão, vale ref_cap.

Uso:  .venv\\Scripts\\python.exe scripts\\ranking_materia_nova.py [saida.xlsx]
Só lê o banco (modo somente leitura); os vetores dos parágrafos vêm do cache biblio_vetor.
"""
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pscpp import config, desempenho, indice  # noqa: E402
from pscpp.nivel2 import _hash  # noqa: E402

K = 2  # respostas fictícias no acerto do capítulo (suavização)


def consulta(texto, ref):
    t = re.sub(r"(?i)(de acordo com|segundo|conforme|according to)[^,:]{0,160}?\)\s*,?", " ", texto or "")
    return t[:1200] + "\n" + (ref or "")


def rotulo_item(titulo):
    m = re.search(r"(?i)\bcap\b|\bcap[\s.]*\d|cap[ií]tulo", titulo)
    if m and m.start() > 0:
        return titulo[m.start():].strip(" -–")
    if " - " in titulo:
        return titulo.split(" - ", 1)[1].strip()
    return titulo


def norm(v):
    n = np.linalg.norm(v)
    return v / n if n else v


def main(saida):
    con = sqlite3.connect(f"file:{config.DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    tops = [dict(r) for r in con.execute("SELECT id, titulo, tipo, obra, capitulo FROM giro_topico WHERE obra IS NOT NULL")]
    por_grupo = defaultdict(list)
    for t in tops:
        por_grupo[(t["obra"], t["capitulo"])].append(t)

    # gravações de cada tópico (chave da janela = "nome minúsculo|bytes")
    chaves = defaultdict(set)
    grav_n = defaultdict(lambda: [0, 0])
    feitas = {r[0] for r in con.execute("""SELECT DISTINCT lower(g.nome) || '|' || g.bytes FROM gravacao g
                                            JOIN transcricao x ON x.caminho = g.caminho""")}
    for chave, top in con.execute("SELECT chave, topico FROM gravacao_unica WHERE topico IS NOT NULL"):
        chaves[top].add(chave)
        grav_n[top][0] += 1
        grav_n[top][1] += chave in feitas

    # vetor do tópico: título + média das janelas das suas gravações (ou dos parágrafos das seções ligadas)
    print("vetores dos tópicos…", flush=True)
    jan_txt = defaultdict(list)
    for chave, texto in con.execute("SELECT chave, texto FROM janela"):
        jan_txt[chave].append(texto)
    cache_t = config.BASE / "desempenho" / "vetores_topicos_ranking.npz"   # fora do git (*.npz)
    vt = {int(k): v for k, v in np.load(cache_t).items()} if cache_t.exists() and "--refazer" not in sys.argv else {}
    faltam_t = [t for t in tops if t["id"] not in vt]
    titulos = indice.vetores([t["titulo"] for t in faltam_t]) if faltam_t else []
    print(f"  {len(tops)} tópicos, {sum(len(v) for v in jan_txt.values())} janelas", flush=True)
    for i, (t, vtit) in enumerate(zip(faltam_t, titulos)):
        if i % 100 == 0:
            print(f"  tópico {i}/{len(tops)}", flush=True)
        textos = [x for c in chaves[t["id"]] for x in jan_txt.get(c, [])]
        partes = [vtit]
        if textos:
            partes.append(norm(np.mean(indice.vetores(textos), axis=0)))
        else:
            hs = [_hash(r[0]) for r in con.execute("""SELECT p.texto FROM biblio_paragrafo p JOIN topico_secao x
                     ON x.secao = p.secao WHERE x.topico = ? AND length(p.texto) > 40""", (t["id"],))]
            vs = [indice.de_blob(r[0]) for h in hs for r in con.execute("SELECT vetor FROM biblio_vetor WHERE hash = ?", (h,))]
            if vs:
                partes.append(norm(np.mean(vs, axis=0)))
        vt[t["id"]] = norm(np.mean(partes, axis=0))
    if faltam_t:
        np.savez(cache_t, **{str(k): v for k, v in vt.items()})

    # questões SP válidas e respostas de simulado
    print("questões…", flush=True)
    qs = [dict(r) for r in con.execute("""SELECT id, obra, secao, texto, referencia FROM questao q
             WHERE origem = 'SP' AND COALESCE(texto, '') != '' AND id NOT IN (SELECT questao FROM questao_invalida)""")]
    resp = defaultdict(lambda: [0, 0.0])
    for qid, ac in con.execute(f"""SELECT r.questao, r.acerto FROM resposta r JOIN questao q ON q.id = r.questao
                                   WHERE 1=1 {desempenho.DE_SIMULADO}"""):
        resp[qid][0] += 1
        resp[qid][1] += ac or 0
    cand = {}
    for q in qs:
        g = por_grupo.get((q["obra"], q["secao"])) or por_grupo.get((q["obra"], None))
        if g:
            cand[q["id"]] = g
    multi = [q for q in qs if q["id"] in cand and len(cand[q["id"]]) > 1]
    # vetores das questões: cache do classificador (scripts/desempenho.py, mesmo modelo e mesmo texto de consulta)
    cache_q = config.BASE / "desempenho" / "vetores_questoes.npz"
    vq = dict(np.load(cache_q)) if cache_q.exists() else {}
    falta_q = [q for q in multi if q["id"] not in vq]
    print(f"  {len(multi)} questões em capítulos com mais de um tópico; {len(falta_q)} sem vetor em cache", flush=True)
    if falta_q:
        vq.update(zip([q["id"] for q in falta_q], indice.vetores([consulta(q["texto"], q["referencia"]) for q in falta_q])))
    dono = {}
    for q in qs:
        g = cand.get(q["id"])
        if not g:
            continue
        dono[q["id"]] = g[0]["id"] if len(g) == 1 else max(g, key=lambda t: float(vq[q["id"]] @ vt[t["id"]]))["id"]

    # acerto de referência em degraus: capítulo → obra → geral, cada um suavizado para o de cima (K respostas)
    ac_grupo, ac_obra = defaultdict(lambda: [0, 0.0]), defaultdict(lambda: [0, 0.0])
    geral = [0, 0.0]
    for q in qs:
        n, a = resp.get(q["id"], (0, 0.0))
        geral[0] += n
        geral[1] += a
        ac_obra[q["obra"]][0] += n
        ac_obra[q["obra"]][1] += a
        g = cand.get(q["id"])
        if g:
            key = (g[0]["obra"], g[0]["capitulo"])
            ac_grupo[key][0] += n
            ac_grupo[key][1] += a
    p_geral = geral[1] / geral[0] if geral[0] else 0.0

    def suave(par, ref):
        return (par[1] + K * ref) / (par[0] + K)

    por_top = defaultdict(lambda: [0, 0, 0.0])  # questões, respostas, acertos
    for qid, tid in dono.items():
        n, a = resp.get(qid, (0, 0.0))
        por_top[tid][0] += 1
        por_top[tid][1] += n
        por_top[tid][2] += a

    # % do texto do tópico coberto pelas suas próprias gravações (transcrição)
    print("cobertura…", flush=True)
    linhas = []
    for t in (x for x in tops if x["tipo"] == "Matéria Nova"):
        # texto do item: a seção cujo título bate com o item; sem ela, as seções para onde a gravação do tópico aponta
        base = "título"
        secs = [r[0] for r in con.execute("SELECT DISTINCT secao FROM topico_secao WHERE topico = ? AND origem = 'titulo'", (t["id"],))]
        if not secs:
            base = "gravação"
            secs = [r[0] for r in con.execute("SELECT DISTINCT secao FROM topico_secao WHERE topico = ?", (t["id"],))]
        if not secs:
            base = "—"
        marca = ','.join('?' * len(secs)) or 'NULL'
        pars = con.execute(f"SELECT id, length(texto) FROM biblio_paragrafo WHERE secao IN ({marca})", secs).fetchall()
        total = sum(c for _, c in pars)
        gv = con.execute(f"SELECT COALESCE(SUM(gravado), 0) FROM biblio_secao WHERE id IN ({marca})", secs).fetchone()[0]
        tot_s = con.execute(f"SELECT COALESCE(SUM(chars), 0) FROM biblio_secao WHERE id IN ({marca})", secs).fetchone()[0]
        cobre = 0
        if pars and chaves[t["id"]]:
            ouv = {r[0] for r in con.execute(f"""SELECT DISTINCT o.paragrafo FROM biblio_ouvido o JOIN janela j ON j.id = o.janela
                     WHERE j.chave IN ({','.join('?' * len(chaves[t['id']]))})""", list(chaves[t["id"]]))}
            cobre = sum(c for pid, c in pars if pid in ouv)
        nq, nr, na = por_top[t["id"]]
        p_cap = suave(ac_grupo[(t["obra"], t["capitulo"])], suave(ac_obra[t["obra"]], p_geral))
        indice_perf = (na + K * p_cap) / (nr + K)
        linhas.append({
            "materia": desempenho.obra_nome(t["obra"]) or t["obra"], "item": rotulo_item(t["titulo"]), "questoes": nq,
            "gravado": gv / tot_s if tot_s else None, "proprio": cobre / total if total else None, "base": base,
            "indice": indice_perf, "topico": t["id"], "titulo": t["titulo"],
            "obra": t["obra"], "capitulo": t["capitulo"] or "", "respostas": nr, "acertos": na,
            "acerto": na / nr if nr else None, "acerto_cap": p_cap,
            "grav": f"{grav_n[t['id']][1]}/{grav_n[t['id']][0]}", "sem_texto": not total})
    linhas.sort(key=lambda x: (x["indice"], -x["questoes"]))
    nomes = {t["id"]: t["titulo"] for t in tops}
    mn = {x["topico"] for x in linhas}
    questoes = sorted(((qid, tid, nomes[tid], *resp.get(qid, (0, 0.0))) for qid, tid in dono.items() if tid in mn),
                      key=lambda r: (r[1], r[0]))
    escrever(linhas, saida, questoes)
    return linhas


def escrever(linhas, saida, questoes=()):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    ws = wb.active
    ws.title = "Ranking Matéria Nova"
    cab = ["#", "Matéria", "Capítulo / item / subitem", "Questões nos simulados práticos", "% gravado (pasta do tópico)",
           "Índice de performance", "Tópico nº", "Respostas", "Acertos", "Acerto bruto", "Acerto do capítulo",
           "% coberto só pela gravação do tópico", "Base do % (seções)", "Gravações do tópico transcritas", "Título na planilha"]
    ws.append(cab)
    for i, x in enumerate(linhas, 1):
        ws.append([i, x["materia"], x["item"], x["questoes"], x["gravado"], x["indice"], x["topico"], x["respostas"],
                   x["acertos"], x["acerto"], x["acerto_cap"], x["proprio"], x["base"], x["grav"], x["titulo"]])
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="0F2440")
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for row in ws.iter_rows(min_row=2):
        for idx in (4, 5, 9, 10, 11):  # % gravado, índice, acerto bruto, acerto do capítulo, % só da gravação
            row[idx].number_format = "0%"
    for i, w in enumerate([5, 30, 48, 14, 14, 13, 9, 10, 9, 10, 11, 14, 11, 12, 60], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = ws.dimensions
    qs_ws = wb.create_sheet("Questões por tópico")
    qs_ws.append(["Questão", "Tópico nº", "Tópico", "Respostas", "Acertos"])
    for r in questoes:
        qs_ws.append(list(r))
    for i, w in enumerate([12, 9, 70, 10, 9], 1):
        qs_ws.column_dimensions[get_column_letter(i)].width = w
    nota = wb.create_sheet("Como ler")
    for linha in (__doc__ or "").strip().splitlines():
        nota.append([linha])
    nota.column_dimensions["A"].width = 120
    wb.save(saida)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    saida = Path(args[0] if args else Path.home() / "ArquivosMarcelo" / "Claude" / "Ranking_Materia_Nova_Gravacoes.xlsx")
    ls = main(saida)
    print(f"{len(ls)} tópicos → {saida}")
    for x in ls[:25]:
        g = "—" if x["gravado"] is None else f"{x['gravado']:.0%}"
        pr = "—" if x["proprio"] is None else f"{x['proprio']:.0%}"
        print(f"{x['indice']:.0%}  q={x['questoes']:3d}  grav={g:>4} própria={pr:>4} ({x['base']:8}) {x['grav']:>5}  {x['materia'][:28]:28} | {x['item'][:60]}")
