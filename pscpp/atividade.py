"""Diário de estudo por seção e o que ele muda no plano (docs/plataforma/MODELO_dados.md).

- `leitura`: o leitor registra o tempo em cada seção (POST /api/leitura).
- vista `atividade` (migração 014): leitura, gravação, card, giro e questão, cada um nas seções que tocou.
- `estado_secao`: nível, última exposição e acerto das questões, derivados da atividade.
- `giros_implicitos`: estudo fora do plano que cobre ≥ `exposicao_giro` do texto do tópico desde o último giro
  conta como um giro (sem recall); `agenda.estado_topicos` soma esses giros, então o tópico não volta repetido.
"""
import datetime
from collections import defaultdict

from fastapi import APIRouter
from pydantic import BaseModel

from . import config

EXPOE = ("leitura", "gravacao", "gravacao_secao", "card")  # o que conta como estudar a seção (questão de simulado sozinha não conta)
# o que fecha giro fora do plano: só o feito na plataforma. As gravações antigas já são os giros da planilha
# (contá-las de novo inflava os giros); a gravação feita no leitor (gravacao_secao) entra.
EXPOE_PLANO = ("leitura", "gravacao_secao", "card")


def registrar_leitura(con, secao, segundos, topico=None, quando=None):
    quando = quando or datetime.datetime.now().isoformat(sep=" ", timespec="seconds")
    con.execute("INSERT INTO leitura(quando, secao, segundos, topico) VALUES (?,?,?,?)",
                (quando, int(secao), int(segundos), topico))
    con.commit()


def _exposicoes(con, desde=None, tipos=EXPOE, secao=None):
    """[(data, secao)] de atividade que conta como estudar a seção. Leitura só se o tempo bastou para o texto."""
    cps = float(config.obter(con, "leitura_cps_max"))
    filtro, args = "", []
    if desde:
        filtro, args = filtro + " AND a.quando >= ?", args + [desde]
    if secao is not None:
        filtro, args = filtro + " AND a.secao = ?", args + [secao]
    return con.execute(f"""
        SELECT substr(a.quando, 1, 10) dia, a.secao FROM atividade a JOIN biblio_secao s ON s.id = a.secao
        WHERE a.tipo IN ({','.join('?' * len(tipos))}) {filtro}
          AND (a.tipo <> 'leitura' OR a.duracao_s >= MAX(10, s.chars / ?))
        GROUP BY dia, a.secao ORDER BY dia""", (*tipos, *args, cps)).fetchall()


def giros_implicitos(con, ultimos):
    """{topico: [datas]} de giros que o estudo fora do plano fechou. `ultimos`: {topico: data do último giro}."""
    limite = float(config.obter(con, "exposicao_giro"))
    secs = defaultdict(dict)
    for t, s, ch in con.execute("""SELECT DISTINCT x.topico, s.id, s.chars FROM topico_secao x
                                   JOIN biblio_secao s ON s.id = x.secao WHERE s.chars > 0"""):
        secs[t][s] = ch
    if not secs:
        return {}
    por_secao = defaultdict(list)
    for dia, s in _exposicoes(con, tipos=EXPOE_PLANO):
        por_secao[s].append(dia)
    out = {}
    for t, ss in secs.items():
        total = sum(ss.values())
        desde = ultimos.get(t) or ""
        dias = sorted({(d, s) for s in ss for d in por_secao.get(s, []) if d > desde})
        vistos, datas = set(), []
        for d, s in dias:
            vistos.add(s)
            if sum(ss[x] for x in vistos) >= limite * total and (not datas or datas[-1] != d):  # no máximo 1 por dia
                datas.append(d)
                vistos = set()
        if datas:
            out[t] = datas
    return out


def estado_secao(con, sid):
    """Nível e histórico da seção (derivado; nada aqui é digitado)."""
    s = con.execute("SELECT chars, gravado FROM biblio_secao WHERE id = ?", (sid,)).fetchone()
    if not s:
        return None
    exp = [d for d, _ in _exposicoes(con, secao=sid)]
    q = con.execute("SELECT COUNT(*), SUM(resultado) FROM atividade WHERE secao = ? AND tipo = 'questao'", (sid,)).fetchone()
    c = con.execute("SELECT COUNT(*), AVG(resultado) FROM atividade WHERE secao = ? AND tipo = 'card'", (sid,)).fetchone()
    gravado = (s["gravado"] or 0) / s["chars"] if s["chars"] else 0
    acerto = (q[1] or 0) / q[0] if q[0] else None
    nivel = 3 if gravado >= 0.5 and ((acerto or 0) >= 0.7 or (c[1] or 0) >= 3) else 2 if gravado >= 0.5 else 1
    return {"nivel": nivel, "gravado": gravado, "exposicoes": len(set(exp)), "ultima": max(exp) if exp else None,
            "questoes": q[0], "acerto": acerto, "cards": c[0], "familiaridade": c[1]}


class Leitura(BaseModel):
    secao: int
    segundos: int
    topico: int | None = None


def rotas(con):
    r = APIRouter()

    @r.post("/api/leitura")
    def leitura(b: Leitura):
        if b.segundos >= 5:
            registrar_leitura(con, b.secao, min(b.segundos, 3 * 3600), b.topico)
        return {"ok": True}

    r.get("/api/biblio/secao/{sid}/estado")(lambda sid: estado_secao(con, int(sid)))
    return r
