"""R3 · Gravação × questões.

Para cada questão (SP, IA e qualquer origem nova), o texto que a banca cobra = enunciado + alternativa correta.
  questao_trecho(questao, janela, score): as 3 janelas de gravação mais próximas (cosseno ≥ PISO), entre as
      gravações da mesma obra da questão (ou todas, se a gravação não tem obra);
  questao_passagem(questao, trecho, cosseno, rrf): as 3 passagens do livro da obra da questão (busca híbrida).
"Cobre" = score ≥ `limite_questao` (config). Incremental: questão nova ou com texto mudado (hash) é recalculada;
gravação nova só é comparada às questões da obra dela."""
import hashlib
import json

import numpy as np

from . import config, indice, questoes, trechos

ETAPA = "questao"
PISO = 0.45      # abaixo disso o par nem é guardado
TOPO = 3


def limite(con):
    return float(config.obter(con, "limite_questao"))


def texto_cobrado(con, qid):
    """Enunciado + alternativa correta (o que a gravação precisa explicar)."""
    q = questoes.carregar(con, [qid])
    if not q:
        return ""
    q = q[0]
    g = (con.execute("SELECT gabarito FROM questao WHERE id = ?", (qid,)).fetchone()[0] or "").strip().upper()[:1]
    return (q["enunciado"] + " " + (q["alternativas"].get(g) or "")).strip()


def vetores_questoes(con, ix, embed=None, aviso=print):
    """Atualiza `questao_vetor` no índice (só questões novas ou com texto mudado). Devolve os ids recalculados."""
    indice.preparar(ix)
    tem = dict(ix.execute("SELECT questao, hash FROM questao_vetor"))
    ids = [r[0] for r in con.execute("""SELECT id FROM questao WHERE (origem != 'SP' OR COALESCE(texto, '') != '')
                                         AND id NOT IN (SELECT questao FROM questao_invalida)""")]
    mudou = []
    lote = []
    for qid in ids:
        t = texto_cobrado(con, qid)
        if not t:
            continue
        h = hashlib.md5(t.encode()).hexdigest()[:12]
        if tem.get(qid) != h:
            lote.append((qid, h, t))
    for k in range(0, len(lote), 256):
        parte = lote[k:k + 256]
        vs = indice.vetores([t for _, _, t in parte], embed)
        ix.executemany("INSERT OR REPLACE INTO questao_vetor VALUES (?,?,?)",
                       [(q, h, indice.para_blob(v)) for (q, h, _), v in zip(parte, vs)])
        ix.commit()
        mudou += [q for q, _, _ in parte]
        if aviso and len(lote) > 256:
            aviso(f"  questões: {min(k + 256, len(lote))}/{len(lote)} vetores")
    return mudou


def _matriz_questoes(con, ix):
    obra = dict(con.execute("SELECT id, obra FROM questao"))
    rows = ix.execute("SELECT questao, vetor FROM questao_vetor").fetchall()
    rows = [r for r in rows if r[0] in obra]
    ids = [r[0] for r in rows]
    mat = np.frombuffer(b"".join(r[1] for r in rows), dtype=np.float32).reshape(len(rows), -1) if rows \
        else np.zeros((0, 384), dtype=np.float32)
    return ids, np.array([obra[i] or "" for i in ids]), mat


def _podar(con, qids):
    """Mantém só as TOPO melhores janelas de cada questão."""
    for q in qids:
        con.execute("""DELETE FROM questao_trecho WHERE questao = ? AND janela NOT IN
                       (SELECT janela FROM questao_trecho WHERE questao = ? ORDER BY score DESC LIMIT ?)""", (q, q, TOPO))


def obras_gravacoes(con):
    return dict(con.execute("""SELECT u.chave, COALESCE(u.obra, t.obra) FROM gravacao_unica u
                               LEFT JOIN giro_topico t ON t.id = u.topico"""))


def ligar_janelas(con, ix, chaves, qids_restritos=None):
    """Compara as janelas das `chaves` com as questões (da mesma obra) e grava os pares ≥ PISO."""
    ids, obras_q, mat = _matriz_questoes(con, ix)
    if not ids:
        return set()
    if qids_restritos is not None:
        sel = np.isin(np.array(ids), list(qids_restritos))
    else:
        sel = np.ones(len(ids), dtype=bool)
    obra_de = obras_gravacoes(con)
    tocadas = set()
    for chave in chaves:
        js = [r[0] for r in con.execute("SELECT id FROM janela WHERE chave = ?", (chave,))]
        vs = trechos.vetores_janelas(con, ix, js)
        if not vs:
            continue
        jids = list(vs)
        jm = np.stack([vs[j] for j in jids])
        obra = obra_de.get(chave)
        filtro = sel & ((obras_q == obra) if obra else True)
        idx = np.nonzero(filtro)[0]
        if not len(idx):
            continue
        sims = mat[idx] @ jm.T                    # questões × janelas
        for a, qi in enumerate(idx):
            melhores = np.argsort(-sims[a])[:TOPO]
            linhas = [(ids[qi], jids[b], round(float(sims[a, b]), 4)) for b in melhores if sims[a, b] >= PISO]
            if linhas:
                con.executemany("INSERT OR REPLACE INTO questao_trecho(questao, janela, score) VALUES (?,?,?)", linhas)
                tocadas.add(ids[qi])
    _podar(con, tocadas)
    con.commit()
    return tocadas


def passagens(con, ix, qids, livros=None, aviso=print):
    """questao_passagem: as 3 passagens do livro (da obra da questão) mais próximas."""
    if not qids:
        return 0
    livros = livros or indice.Livros(ix)
    vet = {q: indice.de_blob(b) for q, b in ix.execute(
        f"SELECT questao, vetor FROM questao_vetor WHERE questao IN ({','.join('?' * len(qids))})", list(qids))} \
        if len(qids) < 900 else {q: indice.de_blob(b) for q, b in ix.execute("SELECT questao, vetor FROM questao_vetor")}
    obra = dict(con.execute("SELECT id, obra FROM questao"))
    tem_obra = set(livros.cods.tolist())
    n = 0
    for k, q in enumerate(qids):
        if q not in vet:
            continue
        o = obra.get(q)
        res = livros.buscar(vet[q], texto_cobrado(con, q), [o] if o in tem_obra else None, TOPO)
        con.execute("DELETE FROM questao_passagem WHERE questao = ?", (q,))
        con.executemany("INSERT INTO questao_passagem(questao, trecho, obra, pagina, rotulo, cosseno, rrf) VALUES (?,?,?,?,?,?,?)",
                        [(q, t, oo, p, r, round(c, 4), round(s, 5)) for t, oo, p, r, c, s in res])
        n += 1
        if n % 500 == 0:
            con.commit()
            if aviso:
                aviso(f"  questões: {n}/{len(qids)} passagens do livro")
    con.commit()
    return n


def atualizar(con, ix, embed=None, novas=None, aviso=print):
    mudadas = vetores_questoes(con, ix, embed, aviso)
    if mudadas:
        passagens(con, ix, mudadas, aviso=aviso)
        feitas = [r[0] for r in con.execute("SELECT chave FROM etapa_gravacao WHERE etapa = ?", (ETAPA,))]
        con.executemany("DELETE FROM questao_trecho WHERE questao = ?", [(q,) for q in mudadas])
        ligar_janelas(con, ix, feitas, set(mudadas))  # questões mudadas × gravações já ligadas
    pend = [r[0] for r in con.execute("""SELECT chave FROM janela_gravacao WHERE chave NOT IN
                                          (SELECT chave FROM etapa_gravacao WHERE etapa = ?)""", (ETAPA,))]
    if pend:
        t = ligar_janelas(con, ix, pend)   # matriz das questões carregada uma vez para todas as gravações novas
        con.executemany("INSERT OR REPLACE INTO etapa_gravacao(chave, etapa, em) VALUES (?, ?, ?)",
                        [(c, ETAPA, trechos.agora()) for c in pend])
        con.commit()
        if aviso:
            aviso(f"  questões: {len(pend)} gravações · {len(t)} questões ligadas")
    return pend


trechos.ETAPAS.append(("questoes", atualizar))


# ------------------------------------------------------------------ leituras
def trechos_da_questao(con, qid, k=3):
    """Janelas de gravação que respondem a questão (score ≥ limite), com o gid para o tocador."""
    return [dict(r) for r in con.execute("""
        SELECT qt.janela, qt.score, j.inicio, j.fim, u.gid, u.nome FROM questao_trecho qt
        JOIN janela j ON j.id = qt.janela JOIN gravacao_unica u ON u.chave = j.chave
        WHERE qt.questao = ? AND qt.score >= ? ORDER BY qt.score DESC LIMIT ?""", (qid, limite(con), k))]


def cobertura_topico(con, tid, onde, args):
    """% das questões do tópico (mesmo critério do acerto do giro) que as gravações DO tópico cobrem."""
    qs = [r[0] for r in con.execute(f"""SELECT q.id FROM questao q WHERE {onde}
              AND q.id NOT IN (SELECT questao FROM questao_invalida)
              AND ((q.origem = 'SP' AND COALESCE(q.texto, '') != '') OR q.id IN (SELECT id FROM pratica_questao))""", args)]
    if not qs:
        return {"questoes": 0, "cobertas": 0, "pct": None}
    cob = con.execute(f"""SELECT COUNT(DISTINCT qt.questao) FROM questao_trecho qt JOIN janela j ON j.id = qt.janela
              JOIN gravacao_unica u ON u.chave = j.chave
              WHERE u.topico = ? AND qt.score >= ? AND qt.questao IN ({','.join('?' * len(qs))})""",
                      (tid, limite(con), *qs)).fetchone()[0]
    return {"questoes": len(qs), "cobertas": cob, "pct": cob / len(qs)}
