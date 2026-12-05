"""Nível 2 confirmado: as transcrições das gravações cruzadas com o texto da bibliografia na plataforma
(parágrafos de `biblio_paragrafo`, vindos do PPT ou do livro), e os tópicos do giro ligados às seções.

- Ouvido: para cada janela de transcrição (~45 s, R1) de uma gravação com obra, os 3 parágrafos da mesma obra
  mais próximos pelo cosseno (modelo do índice); cobre o parágrafo se cosseno ≥ `limite_coberto`.
  `biblio_secao.ouvido` = caracteres cobertos; `gravado` = azul do PPT ∪ ouvido, por parágrafo.
- Tópico → seções (`topico_secao`): as seções que as gravações do tópico cobrem ('gravacao') e as de título
  mais parecido com o do tópico, na obra do tópico ('titulo').

Roda depois de cada lote do transcritor (etapa 'secoes' de `pscpp.trechos`) e à mão:
    python -m pscpp.nivel2
"""
import hashlib
import re
import sys
from collections import defaultdict

import numpy as np

from . import config, db, gravar, indice, trechos

TOP_PARAGRAFOS = 3
LIMITE_TITULO = 0.5     # cosseno mínimo título do tópico × seção
FOLGA_TITULO = 0.06     # e no máximo esta distância da melhor seção
MAX_TITULO = 4


def _hash(t):
    return hashlib.sha1(t.encode("utf-8")).hexdigest()


def vetores_cache(con, textos, embed=None, aviso=None):
    """Matriz (n × 384) dos textos, calculando só os que ainda não estão em `biblio_vetor`."""
    hs = [_hash(t) for t in textos]
    tem = {}
    unicos = list(dict.fromkeys(hs))
    for i in range(0, len(unicos), 500):
        lote = unicos[i:i + 500]
        for h, v in con.execute(f"SELECT hash, vetor FROM biblio_vetor WHERE hash IN ({','.join('?' * len(lote))})", lote):
            tem[h] = indice.de_blob(v)
    faltam = [(h, t) for h, t in dict(zip(hs, textos)).items() if h not in tem]
    for i in range(0, len(faltam), 2000):
        lote = faltam[i:i + 2000]
        vs = indice.vetores([t for _, t in lote], embed)
        con.executemany("INSERT OR REPLACE INTO biblio_vetor VALUES (?, ?)",
                        [(h, indice.para_blob(v)) for (h, _), v in zip(lote, vs)])
        con.commit()
        tem.update({h: v for (h, _), v in zip(lote, vs)})
        if aviso:
            aviso(f"  vetores: {min(i + 2000, len(faltam))}/{len(faltam)}")
    if not hs:
        return np.zeros((0, 384), dtype=np.float32)
    return np.stack([tem[h] for h in hs]).astype(np.float32)


def _janelas_por_obra(con):
    """{obra: [(janela_id, chave, topico)]} das gravações transcritas com obra."""
    out = defaultdict(list)
    for jid, chave, obra, topico in con.execute("""
            SELECT j.id, j.chave, u.obra, u.topico FROM janela j JOIN gravacao_unica u ON u.chave = j.chave
            WHERE u.obra IS NOT NULL ORDER BY j.id"""):
        out[obra].append((jid, chave, topico))
    return out


def ouvir(con, ix, embed=None, aviso=None):
    """Recalcula `biblio_ouvido` e `biblio_secao.ouvido/gravado`. Devolve {obra: parágrafos cobertos}."""
    limite = float(config.obter(con, "limite_coberto"))
    por_obra = _janelas_por_obra(con)
    obras_texto = {r[0] for r in con.execute("SELECT DISTINCT obra FROM biblio_secao")}
    vj = trechos.vetores_janelas(con, ix)
    linhas, resumo = [], {}
    for obra, js in por_obra.items():
        if obra not in obras_texto:
            continue
        pars = con.execute("""SELECT p.id, p.texto FROM biblio_paragrafo p JOIN biblio_secao s ON s.id = p.secao
                              WHERE s.obra = ? AND p.titulo = 0 AND length(p.texto) >= 40 ORDER BY p.id""",
                           (obra,)).fetchall()
        if not pars:
            continue
        m = vetores_cache(con, [p[1] for p in pars], embed, aviso)
        ids = np.array([p[0] for p in pars])
        cob = set()
        for jid, _, _ in js:
            v = vj.get(jid)
            if v is None:
                continue
            sims = m @ v
            for k in np.argsort(-sims)[:TOP_PARAGRAFOS]:
                if sims[k] >= limite:
                    linhas.append((int(ids[k]), jid, float(sims[k])))
                    cob.add(int(ids[k]))
        resumo[obra] = len(cob)
    con.execute("DELETE FROM biblio_ouvido")
    con.executemany("INSERT INTO biblio_ouvido VALUES (?,?,?)", linhas)
    con.execute("""UPDATE biblio_secao SET
        ouvido = COALESCE((SELECT SUM(p.azul + p.cinza + p.preto + p.vermelho + p.roxo) FROM biblio_paragrafo p
                           WHERE p.secao = biblio_secao.id AND p.id IN (SELECT paragrafo FROM biblio_ouvido)), 0)""")
    gravar.atualizar_gravado(con)  # azul ∪ ouvido, ou tudo se a seção foi gravada no leitor
    con.commit()
    return resumo


RE_PREFIXO = re.compile(r"^\s*(?:[A-Z0-9]{2,8}\s*-\s*|Arte Naval\s*-\s*|R72\s*-\s*)", re.I)


def _titulo_limpo(t):
    t = RE_PREFIXO.sub("", t or "")
    t = re.sub(r"\.{3,}.*$", "", t)  # "....REV2 Arte Naval 01 56' 42''"
    return t.strip()


def ligar_topicos(con, embed=None, aviso=None):
    """Recalcula `topico_secao`. Devolve (tópicos ligados, total de tópicos com texto na obra)."""
    linhas = []
    # pelas gravações do tópico: seções que elas cobrem
    for top, sec, n in con.execute("""
            SELECT u.topico, p.secao, COUNT(*) FROM biblio_ouvido o JOIN janela j ON j.id = o.janela
            JOIN gravacao_unica u ON u.chave = j.chave JOIN biblio_paragrafo p ON p.id = o.paragrafo
            WHERE u.topico IS NOT NULL GROUP BY u.topico, p.secao"""):
        linhas.append((top, sec, "gravacao", float(n)))
    # pelo título, dentro da obra do tópico
    topicos = con.execute("""SELECT id, titulo, obra FROM giro_topico
                             WHERE obra IN (SELECT DISTINCT obra FROM biblio_secao)""").fetchall()
    por_obra = defaultdict(list)
    for t in topicos:
        por_obra[t["obra"]].append(t)
    for obra, ts in por_obra.items():
        secs = con.execute("""SELECT s.id, s.titulo, s.capitulo,
                                     (SELECT group_concat(texto, ' ') FROM (SELECT texto FROM biblio_paragrafo
                                      WHERE secao = s.id ORDER BY ordem LIMIT 4)) corpo
                              FROM biblio_secao s WHERE s.obra = ? ORDER BY s.id""", (obra,)).fetchall()
        textos = [" ".join(((s["titulo"] or "") + ". " + (s["corpo"] or "")).split()[:60]) for s in secs]
        ms = vetores_cache(con, textos, embed, aviso)
        mt = vetores_cache(con, [_titulo_limpo(t["titulo"]) for t in ts], embed, aviso)
        sims = mt @ ms.T
        for i, t in enumerate(ts):
            ordem = np.argsort(-sims[i])[:MAX_TITULO]
            melhor = sims[i][ordem[0]] if len(ordem) else 0
            for k in ordem:
                if sims[i][k] >= LIMITE_TITULO and sims[i][k] >= melhor - FOLGA_TITULO:
                    linhas.append((t["id"], secs[k]["id"], "titulo", float(sims[i][k])))
    con.execute("DELETE FROM topico_secao")
    con.executemany("INSERT OR REPLACE INTO topico_secao VALUES (?,?,?,?)", linhas)
    con.commit()
    ligados = len({l[0] for l in linhas})
    return ligados, len(topicos)


def atualizar(con, ix, embed=None, novas=None, aviso=print):
    r = ouvir(con, ix, embed, aviso)
    lig, tot = ligar_topicos(con, embed, aviso)
    if aviso:
        aviso(f"  nível 2: {sum(r.values())} parágrafos ouvidos em {len(r)} obras; tópicos ligados ao texto {lig}/{tot}")
    return {"paragrafos": sum(r.values()), "obras": len(r), "topicos": lig}


trechos.ETAPAS.append(("secoes", atualizar))




# ------------------------------------------------------------------ questões → seções (sob demanda)
QUESTAO_TOP = 2


def ligar_questoes(con, aviso=print):
    """Recalcula `questao_secao`: para cada questão com obra que tem texto na plataforma, as seções cujos
    parágrafos mais respondem ao enunciado + alternativa correta (BM25 somado por seção). Roda depois de
    importar textos (`python -m pscpp.nivel2 questoes`)."""
    from . import ligacao
    con.execute("INSERT INTO biblio_paragrafo_fts(biblio_paragrafo_fts) VALUES ('rebuild')")
    con.commit()  # não segura o banco durante as consultas
    obras = {r[0] for r in con.execute("SELECT DISTINCT obra FROM biblio_secao")}
    qs = [r for r in con.execute("SELECT id, obra FROM questao WHERE obra IS NOT NULL") if r[1] in obras]
    linhas = []
    for n, (qid, obra) in enumerate(qs, 1):
        consulta = indice.fts_consulta(ligacao.texto_cobrado(con, qid), max_termos=24)
        try:
            rs = con.execute("""
                SELECT secao, SUM(sc) FROM (
                    SELECT p.secao secao, -bm25(biblio_paragrafo_fts) sc FROM biblio_paragrafo_fts
                    JOIN biblio_paragrafo p ON p.id = biblio_paragrafo_fts.rowid JOIN biblio_secao s ON s.id = p.secao
                    WHERE biblio_paragrafo_fts MATCH ? AND s.obra = ? ORDER BY sc DESC LIMIT 30)
                GROUP BY secao ORDER BY 2 DESC LIMIT ?""", (consulta, obra, QUESTAO_TOP)).fetchall()
        except Exception:
            rs = []
        linhas += [(qid, r[0], k + 1, float(r[1])) for k, r in enumerate(rs)]
        if aviso and n % 1000 == 0:
            aviso(f"  questões: {n}/{len(qs)}")
    con.execute("DELETE FROM questao_secao")
    con.executemany("INSERT INTO questao_secao VALUES (?,?,?,?)", linhas)
    con.commit()
    return len({l[0] for l in linhas}), len(qs)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    con = db.conectar()
    if sys.argv[1:2] == ["questoes"]:
        print("questões ligadas a seções: %d/%d" % ligar_questoes(con))
    else:
        atualizar(con, indice.conectar())


if __name__ == "__main__":
    main()
