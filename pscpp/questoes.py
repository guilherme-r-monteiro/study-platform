"""Banco de questões: montagem para resolver na tela, correção e gravação das respostas.

Origem das questões: 'SP' = simulados do curso (ids SP223-14); 'IA' = geradas pelo Claude (ids IA-006-03).
Origem das respostas: 'planilha' = importadas da Base Simulados; 'web' = respondidas na plataforma.
"""
import datetime
import json
import re

ALT = re.compile(r"^\(([a-eA-E])\)\s*", re.M)


QUEBRA_FORTE = re.compile(r"[.:;?!)]\s*$")
ITEM = re.compile(r"^\s*(?:[IVX]{1,4}\s*[-–.)]|\(?[IVX]{1,4}\)|\(\s*\)|[-•–]\s)")


def fluir(texto):
    """Desfaz as quebras de linha do PDF: junta linhas que continuam a frase; mantém quebra depois de
    pontuação final e antes de itens (I -, II -, ( ), -)."""
    linhas = [l.rstrip() for l in (texto or "").strip().split("\n")]
    out = []
    for l in linhas:
        if out and l.strip() and out[-1].strip() and not QUEBRA_FORTE.search(out[-1]) and not ITEM.match(l):
            out[-1] = out[-1] + " " + l.strip()
        else:
            out.append(l.strip())
    return "\n".join(x for i, x in enumerate(out) if x or (i and out[i - 1]))


def separar_alternativas(texto):
    """'enunciado / (a) ... / (b) ...' -> (enunciado, {'A': ..., ...}).
    Sem marcadores (a)…(e), usa o formato do PDF do curso: cada alternativa começa numa linha com um espaço
    à esquerda, e as 5 últimas dessas são A–E. Sem alternativas reconhecíveis: (texto, {})."""
    texto = texto or ""
    partes = ALT.split(texto)
    if len(partes) >= 11:
        enun, alts = partes[0], {}
        for i in range(1, len(partes) - 1, 2):
            alts[partes[i].upper()] = " ".join(partes[i + 1].split())
        return fluir(enun), alts
    linhas = texto.rstrip().split("\n")
    inicios = [i for i, l in enumerate(linhas) if l.startswith(" ") and not l.startswith("  ") and l.strip()]
    if len(inicios) >= 5:
        ini = inicios[-5:]
        alts = {}
        for k, (a, b) in enumerate(zip(ini, ini[1:] + [len(linhas)])):
            alts["ABCDE"[k]] = " ".join(" ".join(linhas[a:b]).split())
        return fluir("\n".join(linhas[:ini[0]])), alts
    return fluir(texto), {}


def carregar(con, ids):
    """Questões para resolver, sem gabarito."""
    out = []
    for qid in ids:
        q = con.execute("SELECT id, origem, simulado, numero, texto, obra, secao, edital FROM questao WHERE id = ?",
                        (qid,)).fetchone()
        if not q:
            continue
        q = dict(q)
        p = con.execute("SELECT dados FROM pratica_questao WHERE id = ?", (qid,)).fetchone()
        if p:
            d = json.loads(p[0])
            enun, alts = d["enunciado"].strip(), {k.upper(): v for k, v in sorted(d["alternativas"].items())}
        else:
            enun, alts = separar_alternativas(q["texto"])
        out.append(dict(id=q["id"], origem=q["origem"], obra=q["obra"], secao=q["secao"], edital=q["edital"],
                        enunciado=enun, alternativas=alts))
    return out


def ids_do_simulado(con, ref):
    """'IA-006' -> ids IA-006-01..; 'SP-223' -> SP223-01.."""
    tipo, num = ref.split("-", 1)
    num = int(num)
    if tipo == "IA":
        return [r[0] for r in con.execute("SELECT id FROM pratica_questao WHERE simulado = ? ORDER BY numero", (num,))]
    return [r[0] for r in con.execute("SELECT id FROM questao WHERE origem = 'SP' AND simulado = ? AND texto != '' "
                                      "ORDER BY numero", (num,))]


def gabarito(con, qid):
    q = con.execute("SELECT gabarito, comentario, referencia, obra, secao, paginas FROM questao WHERE id = ?",
                    (qid,)).fetchone()
    if not q:
        return None
    d = dict(q)
    p = con.execute("SELECT dados FROM pratica_questao WHERE id = ?", (qid,)).fetchone()
    if p:
        x = json.loads(p[0])
        d["comentarios"] = {k.upper(): v for k, v in (x.get("comentario") or {}).items()} \
            if isinstance(x.get("comentario"), dict) else {}
        d["referencia"] = x.get("referencia_abnt") or x.get("referencia") or d["referencia"]
    return d


def registrar(con, tipo, ref, modo, respostas, titulo=None, sessao=None):
    """Grava uma sessão de questões e as respostas (origem 'web'); devolve a correção.
    Questão deixada em branco aparece na correção, mas não é gravada: não conta no acerto e volta a ficar
    disponível para a próxima sessão. `sessao`: acrescenta a uma sessão existente (prática em lote, uma
    questão por vez)."""
    agora = datetime.datetime.now()
    ids = [r["questao"] for r in respostas]
    ant = sessao and con.execute("SELECT questoes FROM sessao WHERE id = ?", (sessao,)).fetchone()
    if ant:
        sid = sessao
        con.execute("UPDATE sessao SET questoes = ?, fim = ? WHERE id = ?",
                    (json.dumps(json.loads(ant[0] or "[]") + ids), agora.isoformat(timespec="seconds"), sid))
    else:
        cur = con.execute("INSERT INTO sessao(tipo, ref, titulo, modo, questoes, inicio, fim) VALUES(?,?,?,?,?,?,?)",
                          (tipo, ref, titulo or ref, modo, json.dumps(ids), agora.isoformat(timespec="seconds"),
                           agora.isoformat(timespec="seconds")))
        sid = cur.lastrowid
    corr, acertos = [], 0
    for k, r in enumerate(respostas):
        g = gabarito(con, r["questao"])
        if not g:
            continue
        marcada = (r.get("resposta") or "").upper() or None
        if not marcada:
            corr.append(dict(questao=r["questao"], resposta=None, acerto=None, **g))
            continue
        ok = 1.0 if marcada == (g["gabarito"] or "").upper() else 0.0
        acertos += ok
        data = (agora + datetime.timedelta(microseconds=k)).isoformat()
        con.execute("INSERT INTO resposta(questao, origem, ordem, data, resposta, acerto, tempo_s, sessao) "
                    "VALUES(?, 'web', NULL, ?, ?, ?, ?, ?)", (r["questao"], data, marcada, ok, r.get("tempo_s"), sid))
        corr.append(dict(questao=r["questao"], resposta=marcada, acerto=ok, **g))
    con.commit()
    respondidas = sum(1 for c in corr if c["resposta"])
    return {"sessao": sid, "acertos": acertos, "total": respondidas, "em_branco": len(corr) - respondidas,
            "correcao": corr}


# ------------------------------------------------------------------ prática em lote (sessão de giro)
def selecionar_pratica(con, onde, args, n=10, excluir=(), hoje=None, aleatorio=None):
    """Sorteia `n` questões do tópico para praticar, sem repetir as de `excluir`.

    Peso de cada questão (sorteio ponderado sem reposição):
      errada na última vez = 5 × (0,5 + acerto previsto) · nunca respondida = 3 · certa na última vez = 1 + dias ÷ 30 (máx. 3).
    O acerto previsto vem da dificuldade da turma (σ(θ + δ − b)): errar uma questão fácil para você pesa mais
    (erro inesperado = lacuna) do que errar uma difícil para todos. Sem dificuldade importada, errada = 5.
    Curso (SP) e IA entram juntos: cada origem recebe a sua fração do peso total, com no mínimo 3 de cada
    quando houver. Questões contestadas ficam de fora. Devolve [{id, origem, motivo}] em ordem aleatória."""
    import random
    rnd = aleatorio or random.Random()
    hoje = hoje or datetime.date.today()
    excl = set(excluir)
    pool = []
    for r in con.execute(f"""
            SELECT q.id, q.origem,
                   (SELECT r.acerto FROM resposta r WHERE r.questao = q.id ORDER BY COALESCE(r.ordem, 100000) DESC, r.data DESC LIMIT 1) ult,
                   (SELECT MAX(substr(r.data, 1, 10)) FROM resposta r WHERE r.questao = q.id) quando
            FROM questao q
            WHERE {onde} AND q.id NOT IN (SELECT questao FROM questao_invalida)
              AND ((q.origem = 'SP' AND COALESCE(q.texto, '') != '') OR q.id IN (SELECT id FROM pratica_questao))""", args):
        if r["id"] in excl:
            continue
        if r["ult"] is None:
            w, motivo = 3.0, "nova"
        elif r["ult"] < 1:
            w, motivo = 5.0, "errada"
        else:
            try:
                dias = (hoje - datetime.date.fromisoformat(r["quando"])).days if r["quando"] else 90
            except ValueError:
                dias = 90
            w, motivo = 1 + min(2.0, max(0, dias) / 30), "certa"
        pool.append(dict(id=r["id"], origem=r["origem"], motivo=motivo, w=w))
    from . import dificuldade
    prev = dificuldade.previsto(con, [p["id"] for p in pool if p["motivo"] == "errada"])
    for p in pool:
        if p["id"] in prev:
            p["w"] = 5.0 * (0.5 + prev[p["id"]])
    grupos = {o: [p for p in pool if p["origem"] == o] for o in ("SP", "IA")}
    peso = {o: sum(p["w"] for p in g) for o, g in grupos.items()}
    tot = sum(peso.values()) or 1
    k = {o: min(len(g), round(n * peso[o] / tot)) for o, g in grupos.items()}
    for o in k:  # no mínimo 3 de cada origem, se houver
        k[o] = max(k[o], min(3, len(grupos[o])))
    while sum(k.values()) > n:
        o = max(k, key=lambda x: k[x])
        k[o] -= 1
    for o in ("SP", "IA"):  # sobrou vaga: completa com a outra origem
        while sum(k.values()) < n and k[o] < len(grupos[o]):
            k[o] += 1
    escolhidas = []
    for o, g in grupos.items():
        g = sorted(g, key=lambda p: -rnd.random() ** (1 / p["w"]))  # Efraimidis–Spirakis
        escolhidas += g[:k[o]]
    rnd.shuffle(escolhidas)
    return [{k2: p[k2] for k2 in ("id", "origem", "motivo")} for p in escolhidas]
