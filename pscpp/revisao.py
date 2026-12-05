"""R5 · Revisão alternada (SP · IA · áudio) com agendamento FSRS por card.

Sessão de um tópico: questões do curso e de IA do tópico (mesmo critério do acerto do giro) e os cards de áudio do
tópico (gravações com o nº do tópico, e as da obra sem tópico — mapas mentais, revisões — do mesmo capítulo).
Prioridade de cada card:
  1. vencido pelo FSRS (o mais atrasado primeiro);
  2. questão errada na última vez, pesando mais o erro inesperado (acerto previsto alto pela dificuldade da turma);
  3. novo (nunca revisado como card);
  4. o resto (já revisado e ainda não vencido) só completa a sessão se faltar card.
A sessão intercala os tipos (SP, áudio, IA, …) mantendo a ordem de prioridade dentro de cada tipo.

Familiaridade: 1 Não lembro · 2 Difícil · 3 Bom · 4 Fácil (Rating do FSRS), gravada em `card_revisao`.
A média da familiaridade do dia sugere o recall do giro (1→20%, 2→50%, 3→80%, 4→100%, arredondado para a opção
mais próxima); o usuário confirma ao concluir o giro. Cards não entram no Desempenho (só simulados)."""
import datetime
import json

from fsrs import Card, Rating, Scheduler

from . import dificuldade

NOTA_RECALL = {1: 0.2, 2: 0.5, 3: 0.8, 4: 1.0}
OPCOES_RECALL = (0.2, 0.4, 0.6, 0.8, 1.0)
_agenda = Scheduler(enable_fuzzing=False)


def agora():
    return datetime.datetime.now(datetime.timezone.utc)


def garantir_cards_questao(con, qids, topico, obra, capitulo):
    con.executemany("INSERT OR IGNORE INTO card(tipo, ref, topico, obra, capitulo) VALUES (?,?,?,?,?)",
                    [("IA" if q.startswith("IA") else "SP", q, topico, obra, capitulo) for q in qids])


def candidatos(con, topico, onde, args):
    """Cards do tópico com a prioridade calculada: [{card, tipo, ref, grupo, ordem, motivo}]."""
    qs = con.execute(f"""
        SELECT q.id, q.origem,
               (SELECT r.acerto FROM resposta r WHERE r.questao = q.id ORDER BY COALESCE(r.ordem, 100000) DESC, r.data DESC LIMIT 1) ult
        FROM questao q WHERE {onde} AND {FILTRO_Q}""", args).fetchall()
    t = con.execute("SELECT obra, capitulo FROM giro_topico WHERE id = ?", (topico,)).fetchone()
    obra, cap = (t[0], t[1]) if t else (None, None)
    garantir_cards_questao(con, [q[0] for q in qs], topico, obra, cap)
    ult = {q[0]: q[2] for q in qs}
    ids_q = [q[0] for q in qs]
    cards = []
    if ids_q:
        cards += con.execute(f"""SELECT c.id, c.tipo, c.ref, e.vence, e.revisoes FROM card c LEFT JOIN card_estado e ON e.card = c.id
                                 WHERE c.tipo IN ('SP', 'IA') AND c.ref IN ({','.join('?' * len(ids_q))})""", ids_q).fetchall()
    cards += con.execute("""SELECT c.id, c.tipo, c.ref, e.vence, e.revisoes FROM card c LEFT JOIN card_estado e ON e.card = c.id
                            WHERE c.tipo = 'AUDIO' AND c.ativo = 1 AND (c.topico = ? OR (c.topico IS NULL AND c.obra = ?
                              AND (? IS NULL OR c.capitulo IS NULL OR c.capitulo = ?)))""", (topico, obra, cap, cap)).fetchall()
    return _priorizar(con, cards, ult)


FILTRO_Q = """q.id NOT IN (SELECT questao FROM questao_invalida)
          AND ((q.origem = 'SP' AND COALESCE(q.texto, '') != '') OR q.id IN (SELECT id FROM pratica_questao))"""


def candidatos_secoes(con, sids):
    """Cards de um trecho da bibliografia (seção ou capítulo): as questões que as seções respondem (questao_secao,
    rank 1) e os cards de áudio cujo trecho cobre parágrafos delas (biblio_ouvido). Sem tópico: a nota entra na
    atividade da seção pela vista `atividade`."""
    sids = list(sids)
    if not sids:
        return []
    marcas = ','.join('?' * len(sids))
    qs = con.execute(f"""
        SELECT DISTINCT q.id, s.obra, s.capitulo,
               (SELECT r.acerto FROM resposta r WHERE r.questao = q.id ORDER BY COALESCE(r.ordem, 100000) DESC, r.data DESC LIMIT 1) ult
        FROM questao_secao x JOIN questao q ON q.id = x.questao JOIN biblio_secao s ON s.id = x.secao
        WHERE x.secao IN ({marcas}) AND x.rank = 1 AND {FILTRO_Q}""", sids).fetchall()
    for q in qs:
        garantir_cards_questao(con, [q[0]], None, q[1], q[2])
    ult = {q[0]: q[3] for q in qs}
    ids_q = list(ult)
    cards = []
    if ids_q:
        cards += con.execute(f"""SELECT c.id, c.tipo, c.ref, e.vence, e.revisoes FROM card c LEFT JOIN card_estado e ON e.card = c.id
                                 WHERE c.tipo IN ('SP', 'IA') AND c.ref IN ({','.join('?' * len(ids_q))})""", ids_q).fetchall()
    cards += con.execute(f"""SELECT DISTINCT c.id, c.tipo, c.ref, e.vence, e.revisoes FROM card c
        LEFT JOIN card_estado e ON e.card = c.id JOIN trecho t ON t.id = c.trecho
        JOIN janela j ON j.chave = t.chave AND j.inicio < t.fim AND j.fim > t.inicio
        JOIN biblio_ouvido o ON o.janela = j.id JOIN biblio_paragrafo p ON p.id = o.paragrafo
        WHERE c.tipo = 'AUDIO' AND c.ativo = 1 AND p.secao IN ({marcas})""", sids).fetchall()
    return _priorizar(con, cards, ult)


def _priorizar(con, cards, ult):
    prev = dificuldade.previsto(con, [r[2] for r in cards if r[1] != "AUDIO" and ult.get(r[2]) is not None and ult[r[2]] < 1])
    ag = agora().isoformat()
    out = []
    for cid, tipo, ref, vence, revs in cards:
        if vence and vence <= ag:
            g, ordem, motivo = 1, vence, "vencido"
        elif vence:
            g, ordem, motivo = 4, vence, "em dia"
        elif tipo != "AUDIO" and ult.get(ref) is not None and ult[ref] < 1:
            g, ordem, motivo = 2, -(prev.get(ref, 0.5)), "errada"
        else:
            g, ordem, motivo = 3, 0, "novo"
        out.append({"card": cid, "tipo": tipo, "ref": ref, "grupo": g, "ordem": ordem, "motivo": motivo})
    return out


def montar(con, topico, onde, args, n=15, aleatorio=None, cs=None):
    """Seleciona e intercala os cards da sessão (`cs`: candidatos já calculados, p. ex. por seção)."""
    import random
    rnd = aleatorio or random.Random()
    cs = candidatos(con, topico, onde, args) if cs is None else cs
    for c in cs:
        c["sorte"] = rnd.random()
    cs.sort(key=lambda c: (c["grupo"], c["ordem"] if isinstance(c["ordem"], float) else 0,
                           c["ordem"] if isinstance(c["ordem"], str) else "", c["sorte"]))
    principais = [c for c in cs if c["grupo"] < 4]
    resto = [c for c in cs if c["grupo"] == 4]
    por_tipo = {t: [c for c in principais if c["tipo"] == t] for t in ("SP", "AUDIO", "IA")}
    # cada tipo com cards recebe uma parte da sessão; o que sobra vai para quem tem mais
    escolhidos = {t: [] for t in por_tipo}
    while sum(map(len, escolhidos.values())) < n and any(len(escolhidos[t]) < len(por_tipo[t]) for t in por_tipo):
        t = min((t for t in por_tipo if len(escolhidos[t]) < len(por_tipo[t])),
                key=lambda t: (len(escolhidos[t]), min([c["grupo"] for c in por_tipo[t][len(escolhidos[t]):]] or [9])))
        escolhidos[t].append(por_tipo[t][len(escolhidos[t])])
    # intercala: a cada volta, um de cada tipo (pela prioridade)
    sessao, k = [], 0
    while any(escolhidos.values()):
        for t in ("SP", "AUDIO", "IA"):
            if escolhidos[t]:
                sessao.append(escolhidos[t].pop(0))
        k += 1
    if len(sessao) < n:
        sessao += resto[:n - len(sessao)]
    con.commit()
    return [{k2: c[k2] for k2 in ("card", "tipo", "ref", "motivo")} for c in sessao]


def revisar(con, card, nota, segundos=None, sessao=None, topico=None, quando=None):
    """Aplica a familiaridade (1–4) ao card pelo FSRS e grava a revisão. Devolve o novo vencimento."""
    if nota not in (1, 2, 3, 4):
        raise ValueError("nota 1–4")
    quando = quando or agora()
    r = con.execute("SELECT fsrs FROM card_estado WHERE card = ?", (card,)).fetchone()
    c = Card.from_json(r[0]) if r and r[0] else Card()
    c, _log = _agenda.review_card(c, Rating(nota), quando)
    con.execute("""INSERT INTO card_estado(card, fsrs, vence, estabilidade, dificuldade, revisoes, ultima) VALUES (?,?,?,?,?,1,?)
                   ON CONFLICT(card) DO UPDATE SET fsrs = excluded.fsrs, vence = excluded.vence, estabilidade = excluded.estabilidade,
                   dificuldade = excluded.dificuldade, revisoes = card_estado.revisoes + 1, ultima = excluded.ultima""",
                (card, c.to_json(), c.due.isoformat(), c.stability, c.difficulty, quando.isoformat()))
    con.execute("INSERT INTO card_revisao(card, data, nota, segundos, sessao, topico) VALUES (?,?,?,?,?,?)",
                (card, datetime.datetime.now().isoformat(timespec="seconds"), nota, segundos, sessao, topico))
    con.commit()
    return {"vence": c.due.isoformat(), "dias": round((c.due - quando).total_seconds() / 86400, 1)}


def recall_sugerido(con, topico, dia=None):
    """Média da familiaridade das revisões do tópico no dia → recall sugerido para o giro."""
    dia = dia or datetime.date.today().isoformat()
    if topico is None:
        return {"n": 0, "media": None, "recall": None}
    notas = [r[0] for r in con.execute("SELECT nota FROM card_revisao WHERE topico = ? AND substr(data, 1, 10) = ?",
                                       (topico, dia))]
    if not notas:
        return {"n": 0, "media": None, "recall": None}
    media = sum(NOTA_RECALL[x] for x in notas) / len(notas)
    return {"n": len(notas), "media": media, "recall": min(OPCOES_RECALL, key=lambda o: abs(o - media))}
