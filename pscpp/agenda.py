"""Agenda de giros adaptativa. Só usa números do banco; as regras são estas, e nada mais:

1. Acerto do tópico = acertos ÷ respostas das questões do mesmo capítulo da obra (todas as origens, menos as
   questões contestadas). Com menos de
   `min_respostas_capitulo` respostas, usa a obra inteira; com menos de `min_respostas_obra`, o tópico fica
   "sem dados" e usa o acerto geral.
2. Intervalo até o próximo giro = sua escala (giro_escala) × fator, arredondado, no mínimo 1 dia e no máximo
   `teto_intervalo_frac` × dias até a prova. O fator vem principalmente do ACTIVE RECALL registrado no último giro:
   fator = peso_recall × fator_recall × avaliação + (1 − peso_recall) × fator_acerto
   (`fatores_recall` pela fração lembrada, `avaliacao_giro` difícil/bom/fácil, `fatores` pela faixa de acerto).
   Giro sem recall registrado (os da planilha) usa só o fator do acerto. Com a dificuldade da turma importada
   (pscpp/dificuldade.py), o fator ainda é multiplicado por exp(0,5·δ), limitado a [0,6; 1,4]: δ < 0 = você erra
   mais do que a sua habilidade prevê para as questões do tópico.
3. Peso do tópico = fração das questões dos simulados do curso que caíram no capítulo (ou obra), dividida
   igualmente entre os tópicos de giro desse capítulo (ou obra); × `peso_materia_nova` nos tópicos "Matéria Nova".
4. Prioridade = peso × carência × risco. Carência = 1 − acerto; com a dificuldade da turma,
   (1 − previsto) × peso_dificil + lacuna × peso_lacuna, lacuna = previsto − σ(logit(previsto) + δ) (motivo: lacuna | difícil | manutenção), com risco = 1 − 2^(−dias desde o último giro ÷ intervalo):
   vale 0,5 no dia em que o giro vence e se aproxima de 1 quanto mais atrasado (não cresce sem limite).
5. Projeção: a cada dia, os tópicos vencidos entram por ordem de prioridade até a capacidade do dia
   (média de giros/dia dos últimos 28 dias, ou o parâmetro `capacidade_dia`); quem entra é considerado feito
   naquele dia e volta depois de um novo intervalo.
"""
import collections
import datetime
import math

from . import atividade, config, dificuldade

DIA = datetime.timedelta(days=1)


# ------------------------------------------------------------------ regras puras (testadas em testes/test_agenda.py)
def fator(acerto, fatores):
    if acerto is None:
        return 1.0
    for lim, f in sorted(fatores, reverse=True):
        if acerto >= lim:
            return f
    return fatores[-1][1]


def dias_escala(giro, escala):
    """Dias da sua escala para o giro `giro` (o último valor vale para giros além da tabela)."""
    if not escala:
        return 1
    if giro in escala:
        return escala[giro]
    menores = [g for g in escala if g <= giro]
    return escala[max(menores)] if menores else escala[min(escala)]


def fator_giro(acerto, fatores, recall=None, avaliacao=None, fatores_recall=None, avaliacoes=None, peso_recall=0.7):
    """Fator do intervalo: recall (com a avaliação do giro) manda; o acerto das questões complementa."""
    fa = fator(acerto, fatores)
    if recall is None or not fatores_recall:
        return fa
    fr = fator(recall, fatores_recall) * (avaliacoes or {}).get(avaliacao or "bom", 1.0)
    return peso_recall * fr + (1 - peso_recall) * fa


def intervalo(giro, acerto, escala, fatores, dias_prova, teto_frac, f=None):
    """`f`: fator já combinado (recall + acerto); sem ele, só o fator do acerto."""
    teto = max(7, int(dias_prova * teto_frac))
    return max(1, min(teto, round(dias_escala(giro, escala) * (fator(acerto, fatores) if f is None else f))))


def carencia(acerto, esperado=None, delta=None, peso_dificil=1.0, peso_lacuna=2.0):
    """Quanto falta no tópico. Sem dificuldade da turma: 1 − acerto. Com ela, separa o que é difícil para todos
    (1 − previsto) da lacuna sua: previsto − estimado, com estimado = σ(logit(previsto) + δ) e δ já encolhido
    (poucas questões não viram lacuna por acaso). Cada parte tem o seu peso."""
    if esperado is None:
        return 1 - acerto
    return (1 - esperado) * peso_dificil + lacuna(esperado, delta) * peso_lacuna


def lacuna(esperado, delta):
    e = min(max(esperado, 1e-6), 1 - 1e-6)
    est = 1 / (1 + math.exp(-(math.log(e / (1 - e)) + (delta or 0))))
    return max(0.0, e - est)


def prioridade(peso, acerto, dias_desde, interv, car=None):
    atraso = (dias_desde / interv) if interv else 0
    risco = 1 - 2 ** (-atraso)
    return peso * (1 - acerto if car is None else car) * risco, atraso


def projetar(itens, inicio, dias, capacidade, escala, fatores, dias_prova, teto_frac):
    """itens: dicts com topico, giro (feitos), ultimo (date|None), acerto_calc, peso.
    Devolve {data: [itens agendados com os números usados]}."""
    estado = {i["topico"]: dict(i) for i in itens}
    for e in estado.values():
        e["interv"] = intervalo(e["giro"] + 1, e["acerto_calc"], escala, fatores, dias_prova, teto_frac, e.get("fator"))
    plano = {}
    for d in range(dias):
        dia = inicio + d * DIA
        cand = []
        for e in estado.values():
            desde = (dia - e["ultimo"]).days if e["ultimo"] else e["interv"]
            if desde >= e["interv"]:
                p, atraso = prioridade(e["peso"], e["acerto_calc"], desde, e["interv"], e.get("carencia"))
                cand.append((p, atraso, desde, e))
        cand.sort(key=lambda x: (-x[0], -x[2]))
        hoje = []
        for p, atraso, desde, e in cand[:capacidade]:
            hoje.append(dict(topico=e["topico"], giro=e["giro"] + 1, intervalo=e["interv"], atraso=round(atraso, 2),
                             prioridade=p, vencido_desde=(dia - (desde - e["interv"]) * DIA).isoformat()))
            e["giro"] += 1
            e["ultimo"] = dia
            e["interv"] = intervalo(e["giro"] + 1, e["acerto_calc"], escala, fatores, dias_prova, teto_frac, e.get("fator"))
        plano[dia.isoformat()] = {"agendados": hoje, "vencidos": len(cand)}
    return plano


# ------------------------------------------------------------------ leitura do banco
def acertos_por_chave(con, fonte="todas"):
    """{('obra', cap): (acertos, n)} e {obra: (acertos, n)} e (acertos, n) geral."""
    filtro = {"todas": "", "curso": "AND q.origem = 'SP'", "ia": "AND q.origem = 'IA'"}[fonte]
    filtro += " AND q.id NOT IN (SELECT questao FROM questao_invalida)"  # questões contestadas não contam
    cap, obra, ger = collections.defaultdict(lambda: [0.0, 0]), collections.defaultdict(lambda: [0.0, 0]), [0.0, 0]
    for o, s, a in con.execute(f"""SELECT q.obra, q.secao, r.acerto FROM resposta r JOIN questao q ON q.id = r.questao
                                    WHERE r.acerto IS NOT NULL {filtro}"""):
        for g in (cap[(o, s)], obra[o], ger):
            g[0] += a
            g[1] += 1
    return cap, obra, ger


def peso_por_chave(con):
    """Fração das questões do curso (SP) por capítulo e por obra."""
    tot = con.execute("SELECT COUNT(*) FROM questao WHERE origem = 'SP'").fetchone()[0] or 1
    cap = {(o, s): n / tot for o, s, n in con.execute(
        "SELECT obra, secao, COUNT(*) FROM questao WHERE origem = 'SP' GROUP BY obra, secao")}
    obra = {o: n / tot for o, n in con.execute("SELECT obra, COUNT(*) FROM questao WHERE origem = 'SP' GROUP BY obra")}
    return cap, obra


def estado_topicos(con, fonte="todas"):
    """Situação atual de cada tópico elegível, com todos os números usados."""
    p = lambda k: config.obter(con, k)
    cap, obra, ger = acertos_por_chave(con, fonte)
    pcap, pobra = peso_por_chave(con)
    dif = dificuldade.por_chave(con)
    geral = ger[0] / ger[1] if ger[1] else 0.75
    eventos, recall = collections.defaultdict(list), {}
    for t, d, rc, av in con.execute("SELECT topico, data, recall, avaliacao FROM giro_evento ORDER BY data, id"):
        eventos[t].append(d)
        recall[t] = (d, rc, av)  # o último giro registrado na plataforma
    tops = [dict(r) for r in con.execute("SELECT * FROM giro_topico WHERE elegivel = 1")]
    # estudo fora do plano (leitura, gravação, cards nas seções do tópico) que fecha um giro: pscpp/atividade.py
    ult = {t["id"]: max([d for d in [t["ultimo"]] + eventos.get(t["id"], []) if d], default=None) for t in tops}
    try:
        livres = atividade.giros_implicitos(con, ult)
    except Exception:  # banco sem as tabelas da bibliografia (testes antigos)
        livres = {}
    # chave de cada tópico e quantos tópicos dividem a mesma chave
    for t in tops:
        a_c = cap.get((t["obra"], t["capitulo"]), [0, 0])
        a_o = obra.get(t["obra"], [0, 0])
        if t["capitulo"] and a_c[1] >= p("min_respostas_capitulo"):
            t.update(acerto=a_c[0] / a_c[1], n=a_c[1], acertos=a_c[0], acerto_fonte="capitulo",
                     chave=f"{t['obra']}|{t['capitulo']}", peso_chave=pcap.get((t["obra"], t["capitulo"]), 0))
        elif a_o[1] >= p("min_respostas_obra"):
            t.update(acerto=a_o[0] / a_o[1], n=a_o[1], acertos=a_o[0], acerto_fonte="obra", chave=t["obra"],
                     peso_chave=pobra.get(t["obra"], 0))
        else:
            t.update(acerto=None, n=a_o[1], acertos=a_o[0], acerto_fonte="sem dados", chave=t["obra"] or "?",
                     peso_chave=pobra.get(t["obra"], 0))
        # giros feitos na plataforma depois do último giro da planilha
        novos = [d for d in eventos.get(t["id"], []) if not t["ultimo"] or d > t["ultimo"]]
        t["giros_livres"] = livres.get(t["id"], [])  # já são posteriores ao último giro
        novos += t["giros_livres"]
        t["giro_total"] = (t["giro"] or 0) + len(novos)
        t["ultimo_total"] = max([d for d in [t["ultimo"]] + novos if d], default=None)
        # recall só vale se for do giro mais recente (um giro posterior lançado na planilha não tem recall)
        d_rc, rc, av = recall.get(t["id"], (None, None, None))
        t["recall"], t["avaliacao"] = (rc, av) if d_rc and d_rc == t["ultimo_total"] else (None, None)
    por_chave = collections.Counter(t["chave"] for t in tops)
    # tópicos no nível da obra dividem só o que sobra da obra depois dos capítulos que já têm tópico próprio
    caps_com_topico = {(t["obra"], t["capitulo"]) for t in tops if t["acerto_fonte"] == "capitulo"}
    for t in tops:
        if t["acerto_fonte"] != "capitulo" and t["peso_chave"]:
            usado = sum(pcap.get(k, 0) for k in caps_com_topico if k[0] == t["obra"])
            t["peso_chave"] = max(0.0, t["peso_chave"] - usado)
    pesos = sorted(t["peso_chave"] / por_chave[t["chave"]] for t in tops if t["peso_chave"])
    mediana = pesos[len(pesos) // 2] if pesos else 0.001
    for t in tops:
        t["peso"] = t["peso_chave"] / por_chave[t["chave"]] if t["peso_chave"] else mediana
        if (t.get("tipo") or "").lower().startswith("matéria nova"):
            t["peso"] *= p("peso_materia_nova")
        t["acerto_calc"] = t["acerto"] if t["acerto"] is not None else geral
        t["fator"] = fator_giro(t["acerto_calc"], p("fatores"), t["recall"], t["avaliacao"], p("fatores_recall"),
                                p("avaliacao_giro"), p("peso_recall"))
        # dificuldade da turma: δ < 0 (erra mais do que a sua habilidade prevê) encurta o intervalo
        d = dif.get(t["chave"])
        if d and d.get("delta") is not None and d.get("acerto_esperado") is not None:
            lim = p("dificuldade_intervalo")
            t["delta"], t["esperado"], t["p_turma"] = d["delta"], d["acerto_esperado"], d.get("p_turma")
            t["fator"] *= min(lim["max"], max(lim["min"], math.exp(lim["meio"] * d["delta"])))
            t["carencia"] = carencia(t["acerto_calc"], t["esperado"], t["delta"], p("peso_dificil"), p("peso_lacuna"))
            t["lacuna"] = lacuna(t["esperado"], t["delta"])
            t["motivo"] = "lacuna" if t["lacuna"] >= 0.02 else "dificil" if t["esperado"] < 0.75 else "manutencao"
        else:
            t["delta"] = t["esperado"] = t["motivo"] = t["lacuna"] = t["p_turma"] = None
            t["carencia"] = 1 - t["acerto_calc"]
    return tops, geral


def capacidade(con, hoje):
    c = config.obter(con, "capacidade_dia")
    if c:
        return int(c)
    ini = (hoje - 28 * DIA).isoformat()
    n = con.execute("SELECT COUNT(*) FROM giro_topico WHERE ultimo >= ? AND ultimo < ?", (ini, hoje.isoformat())).fetchone()[0]
    n += con.execute("SELECT COUNT(*) FROM giro_evento WHERE data >= ? AND data < ?", (ini, hoje.isoformat())).fetchone()[0]
    return max(3, round(n / 28))


def calcular(con, hoje=None, fonte="todas", dias=None, cap=None):
    """Calcula estado + projeção, grava a tabela `agenda` (último cálculo) e devolve tudo.
    `dias`/`cap`: simulação (outra duração ou outra capacidade); com `cap` a tabela `agenda` não é gravada."""
    hoje = hoje or config.hoje()
    p = lambda k: config.obter(con, k)
    escala = dict(con.execute("SELECT giro, dias FROM giro_escala").fetchall())
    dias_prova = (datetime.date.fromisoformat(p("data_prova")) - hoje).days
    tops, geral = estado_topicos(con, fonte)
    itens = [dict(topico=t["id"], giro=t["giro_total"], acerto_calc=t["acerto_calc"], peso=t["peso"], fator=t["fator"], carencia=t["carencia"],
                  ultimo=datetime.date.fromisoformat(t["ultimo_total"]) if t["ultimo_total"] else None) for t in tops]
    simulacao = cap is not None
    cap = cap if simulacao else capacidade(con, hoje)
    plano = projetar(itens, hoje, dias or p("dias_projecao"), cap, escala, p("fatores"), dias_prova, p("teto_intervalo_frac"))
    por_id = {t["id"]: t for t in tops}
    agora = datetime.datetime.now().isoformat(timespec="seconds")
    if not simulacao:
        con.execute("DELETE FROM agenda")
    for dia, v in ({} if simulacao else plano).items():
        for k, it in enumerate(v["agendados"]):
            t = por_id[it["topico"]]
            con.execute("INSERT INTO agenda VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (agora, dia, k, it["topico"], it["giro"], it["intervalo"], t["acerto"], t["acerto_fonte"],
                         t["n"], t["peso"], it["atraso"], it["prioridade"]))
    con.commit()
    # vencidos hoje (mesmo os que não cabem no dia)
    venc = []
    for t in tops:
        iv = intervalo(t["giro_total"] + 1, t["acerto_calc"], escala, p("fatores"), dias_prova, p("teto_intervalo_frac"),
                       t["fator"])
        if t["ultimo_total"]:
            desde = (hoje - datetime.date.fromisoformat(t["ultimo_total"])).days
            prev = datetime.date.fromisoformat(t["ultimo_total"]) + iv * DIA
        else:
            desde, prev = iv, hoje
        pr, atraso = prioridade(t["peso"], t["acerto_calc"], desde, iv, t["carencia"])
        t.update(intervalo=iv, previsto=prev.isoformat(), dias_desde=desde, atraso=round(atraso, 2), prioridade=pr,
                 vencido=desde >= iv)
    return {"hoje": hoje.isoformat(), "capacidade": cap, "dias_prova": dias_prova, "acerto_geral": geral,
            "plano": plano, "topicos": por_id}
