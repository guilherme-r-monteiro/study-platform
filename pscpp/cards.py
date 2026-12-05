"""R4 · Trechos de áudio = cards.

Segmentação: as janelas de R1 (início a cada 30 s) viram trechos de 30–120 s, sem sobreposição, cortados onde o
assunto muda: entre duas janelas vizinhas com cosseno abaixo de (média − 0,5·desvio) da própria gravação, e sempre
que o trecho chegaria a 120 s. As bordas caem no início de um segmento do faster-whisper (pausa da fala).

Cada trecho herda: tópico, obra e capítulo da gravação (o do tópico; sem tópico, o da passagem do livro); a passagem do livro (melhor cosseno de R2 entre as suas janelas) e o
capítulo dela; questões (R3) com score ≥ limite_questao. Frente do card (nesta ordem):
  1. 'questao'  — a questão cobrada que o trecho responde (R3);
  2. 'lacuna'   — frase da passagem do livro com um termo em comum com a fala trocado por ____ (≥ limite_coberto);
  3. 'explique' — "Explique: <tópico ou nome da gravação>".
Card: tabela `card` (tipo SP | IA | AUDIO). Para áudio, ref = "chave|início|fim" (gravação única: cópias não
duplicam). Cards SP/IA são criados quando entram numa sessão de revisão (R5)."""
import json
import re
import unicodedata

import numpy as np

from . import config, ligacao, trechos

ETAPA = "trecho"
MIN_S, MAX_S = 30, 120


def segmentar(janelas, vetores):
    """janelas: [(id, inicio, fim)] em ordem; vetores: {id: vetor}. Devolve [(inicio, fim, [ids])]."""
    if not janelas:
        return []
    sims = []
    for a, b in zip(janelas, janelas[1:]):
        va, vb = vetores.get(a[0]), vetores.get(b[0])
        sims.append(float(va @ vb) if va is not None and vb is not None else 1.0)
    corte = (np.mean(sims) - 0.5 * np.std(sims)) if sims else 0
    out, ini, ids = [], janelas[0][1], [janelas[0][0]]
    for k in range(1, len(janelas)):
        borda = janelas[k][1]
        dur = borda - ini
        if dur >= MAX_S or (dur >= MIN_S and sims[k - 1] < corte) or (dur + 30 > MAX_S and dur >= MIN_S):
            out.append((ini, borda, ids))
            ini, ids = borda, []
        ids.append(janelas[k][0])
    fim = janelas[-1][2]
    if out and fim - ini < MIN_S / 2 and out[-1][1] - out[-1][0] + (fim - ini) <= MAX_S + 30:
        a, _, ids0 = out.pop()          # sobra curta no fim: junta ao anterior
        out.append((a, fim, ids0 + ids))
    else:
        out.append((ini, fim, ids))
    return out


def texto_entre(segmentos, ini, fim):
    return " ".join(s[2].strip() for s in segmentos if s[0] >= ini - 0.01 and s[0] < fim - 0.01 and s[2].strip())


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def lacuna(passagem, fala):
    """Pergunta-gatilho tirada da passagem: a frase com mais termos em comum com a fala, com o termo comum mais longo
    (ou um número) trocado por ____. None se nenhuma frase tem termo em comum."""
    fala_t = {_sem_acento(w) for w in re.findall(r"\w+", fala) if len(w) > 4 or w.isdigit()}
    melhor = None
    for fr in re.split(r"(?<=[.;:!?])\s+", passagem or ""):
        fr = fr.strip()
        if not 40 <= len(fr) <= 320:
            continue
        palavras = re.findall(r"\w+", fr)
        comuns = [w for w in palavras if _sem_acento(w) in fala_t and (len(w) > 4 or w.isdigit())]
        if comuns and (melhor is None or len(set(comuns)) > melhor[0]):
            alvo = next((w for w in comuns if w.isdigit()), max(comuns, key=len))
            melhor = (len(set(comuns)), re.sub(rf"\b{re.escape(alvo)}\b", "____", fr, count=1), alvo)
    return (melhor[1], melhor[2]) if melhor else None


def atualizar(con, ix, embed=None, novas=None, aviso=print):
    """Recorta em trechos as gravações ainda não recortadas (ou refeitas) e cria/atualiza os cards de áudio."""
    pend = [r[0] for r in con.execute("""SELECT chave FROM janela_gravacao WHERE chave NOT IN
                                          (SELECT chave FROM etapa_gravacao WHERE etapa = ?)""", (ETAPA,))]
    if not pend:
        return []
    info = {r[0]: r[1:] for r in con.execute("""SELECT u.chave, u.topico, COALESCE(u.obra, t.obra), t.titulo, u.nome, t.capitulo
                                                FROM gravacao_unica u LEFT JOIN giro_topico t ON t.id = u.topico""")}
    for chave in pend:
        recortar(con, ix, chave, info.get(chave, (None,) * 5))
        con.execute("INSERT OR REPLACE INTO etapa_gravacao(chave, etapa, em) VALUES (?, ?, ?)", (chave, ETAPA, trechos.agora()))
        con.commit()
        if aviso:
            n = con.execute("SELECT COUNT(*) FROM trecho WHERE chave = ?", (chave,)).fetchone()[0]
            aviso(f"  trechos: {chave.split('|')[0]} · {n} cards")
    return pend


def recortar(con, ix, chave, info):
    topico, obra, titulo, nome, cap_topico = info
    js = con.execute("SELECT id, inicio, fim FROM janela WHERE chave = ? ORDER BY inicio", (chave,)).fetchall()
    vs = trechos.vetores_janelas(con, ix, [j[0] for j in js])
    r = con.execute("""SELECT t.segmentos FROM transcricao t JOIN gravacao g ON g.caminho = t.caminho
                       WHERE lower(g.nome) || '|' || g.bytes = ? ORDER BY t.criado_em LIMIT 1""", (chave,)).fetchone()
    segs = json.loads(r[0] or "[]") if r else []
    lim_cob, lim_q = float(config.obter(con, "limite_coberto")), ligacao.limite(con)
    velhos = {r[0] for r in con.execute("SELECT ref FROM card WHERE tipo = 'AUDIO' AND ref LIKE ? ESCAPE '\\'",
                                         (chave.replace("%", "\\%").replace("_", "\\_") + "|%",))}
    con.execute("DELETE FROM trecho WHERE chave = ?", (chave,))
    refs = set()
    for ini, fim, ids in segmentar([tuple(j) for j in js], vs):
        marc = ",".join("?" * len(ids))
        f = con.execute(f"""SELECT f.trecho, f.obra, f.pagina, f.rotulo, f.cosseno, l.capitulo FROM trecho_fonte f
                            LEFT JOIN livro_trecho l ON l.trecho = f.trecho WHERE f.janela IN ({marc})
                            ORDER BY f.cosseno DESC LIMIT 1""", ids).fetchone()
        qs = con.execute(f"""SELECT questao, MAX(score) s FROM questao_trecho WHERE janela IN ({marc}) AND score >= ?
                             GROUP BY questao ORDER BY s DESC""", (*ids, lim_q)).fetchall()
        texto = texto_entre(segs, ini, fim)
        cap = cap_topico or (f[5] if f else None)   # gravação de tópico: o capítulo do tópico manda
        if qs:
            frente_tipo, frente = "questao", qs[0][0]
        else:
            lac = None
            if f and f[4] >= lim_cob:
                r = ix.execute("SELECT texto FROM trechos WHERE id = ?", (f[0],)).fetchone()
                lac = lacuna(r[0] if r else "", texto)
            if lac:
                frente_tipo, frente = "lacuna", lac[0]
            else:
                frente_tipo, frente = "explique", "Explique: " + (titulo or re.sub(r"\.[^.]+$", "", nome or chave.split("|")[0]))
        tid = con.execute("""INSERT INTO trecho(chave, inicio, fim, texto, topico, obra, capitulo, livro_trecho, pagina,
                             rotulo, cosseno_livro, questoes, frente_tipo, frente) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (chave, ini, fim, texto, topico, obra or (f[1] if f else None), cap, f[0] if f else None,
                           f[2] if f else None, f[3] if f else None, f[4] if f else None,
                           ",".join(q for q, _ in qs[:5]), frente_tipo, frente)).lastrowid
        ref = f"{chave}|{ini:g}|{fim:g}"
        refs.add(ref)
        con.execute("""INSERT INTO card(tipo, ref, trecho, topico, obra, capitulo, ativo) VALUES ('AUDIO', ?, ?, ?, ?, ?, 1)
                       ON CONFLICT(tipo, ref) DO UPDATE SET trecho = excluded.trecho, topico = excluded.topico,
                       obra = excluded.obra, capitulo = excluded.capitulo, ativo = 1""",
                    (ref, tid, topico, obra or (f[1] if f else None), cap))
    # trechos que sumiram (transcrição refeita): o card fica, inativo, com o histórico de revisão
    con.executemany("UPDATE card SET ativo = 0, trecho = NULL WHERE tipo = 'AUDIO' AND ref = ?", [(r,) for r in velhos - refs])


trechos.ETAPAS.append(("cards", atualizar))


# ------------------------------------------------------------------ um card só (validar o conceito)
def melhor_gravacao(con):
    """Gravação transcrita de tópico mais bem ligada ao livro: média do melhor cosseno das janelas."""
    r = con.execute("""SELECT j.chave, AVG(m) FROM (SELECT f.janela, MAX(f.cosseno) m FROM trecho_fonte f GROUP BY f.janela) x
                       JOIN janela j ON j.id = x.janela JOIN gravacao_unica u ON u.chave = j.chave
                       WHERE u.topico IS NOT NULL GROUP BY j.chave ORDER BY 2 DESC LIMIT 1""").fetchone()
    return r[0] if r else None


def card_unico(con, ix, chave=None):
    """Recorta uma gravação e deixa ativo só o trecho mais bem ligado ao livro (frente lacuna/questão primeiro).
    Os cards em massa ficam desligados: `trechos atualizar` não roda esta etapa sem `--etapas cards`."""
    chave = chave or melhor_gravacao(con)
    if not chave:
        return None
    info = con.execute("""SELECT u.topico, COALESCE(u.obra, t.obra), t.titulo, u.nome, t.capitulo FROM gravacao_unica u
                          LEFT JOIN giro_topico t ON t.id = u.topico WHERE u.chave = ?""", (chave,)).fetchone()
    recortar(con, ix, chave, tuple(info))
    m = con.execute("""SELECT id, frente_tipo FROM trecho WHERE chave = ? ORDER BY frente_tipo != 'questao',
                       COALESCE(cosseno_livro, 0) DESC LIMIT 1""", (chave,)).fetchone()
    if m[1] != "questao":   # a lacuna automática ainda erra o alvo: para validar, a frente é o tema do tópico
        con.execute("UPDATE trecho SET frente_tipo = 'explique', frente = ? WHERE id = ?",
                    ("Explique: " + (info[2] or re.sub(r"\.[^.]+$", "", info[3] or "")), m[0]))
    con.execute("UPDATE card SET ativo = 0 WHERE tipo = 'AUDIO' AND (trecho IS NULL OR trecho != ?)", (m[0],))
    con.commit()
    return dict(con.execute("""SELECT c.id card, t.* FROM trecho t JOIN card c ON c.trecho = t.id AND c.tipo = 'AUDIO'
                               WHERE t.id = ?""", (m[0],)).fetchone())


if __name__ == "__main__":
    import sys
    from . import db, indice
    sys.stdout.reconfigure(encoding="utf-8")
    c = card_unico(db.conectar(), indice.conectar(), sys.argv[1] if len(sys.argv) > 1 else None)
    print(json.dumps(c, ensure_ascii=False, indent=1) if c else "nenhuma gravação ligada")
