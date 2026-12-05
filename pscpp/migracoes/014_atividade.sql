-- Diário de estudo por seção da bibliografia (docs/plataforma/MODELO_dados.md).
-- Só a leitura é registrada aqui; o resto já tem tabela própria e entra pela vista `atividade`.
CREATE TABLE IF NOT EXISTS leitura(id INTEGER PRIMARY KEY AUTOINCREMENT, quando TEXT NOT NULL, secao INTEGER NOT NULL,
    segundos INTEGER NOT NULL, topico INTEGER);
CREATE INDEX IF NOT EXISTS ix_leitura_secao ON leitura(secao, quando);

-- atividade: uma linha por (evento, seção que ele tocou). tipo:
--   leitura  · seção aberta no leitor (segundos)
--   gravacao · gravação sua que cobre a seção (data do arquivo)
--   card     · nota 1–4 num card de revisão (SP/IA pela questão; áudio pelos parágrafos que o trecho cobre)
--   giro     · giro concluído do tópico (todas as seções ligadas ao tópico)
--   questao  · resposta a questão (simulado, prática ou revisão), pela seção que a questão cobra
DROP VIEW IF EXISTS atividade;
CREATE VIEW atividade AS
    SELECT l.quando, 'leitura' AS tipo, l.secao, l.topico, l.segundos AS duracao_s, NULL AS resultado,
           'leitura:' || l.id AS ref
    FROM leitura l
UNION ALL
    SELECT DISTINCT datetime(g.mtime, 'unixepoch', 'localtime'), 'gravacao', p.secao, u.topico, NULL, NULL,
           'gravacao:' || u.chave
    FROM biblio_ouvido o JOIN janela j ON j.id = o.janela JOIN gravacao_unica u ON u.chave = j.chave
    JOIN gravacao g ON g.rowid = u.gid JOIN biblio_paragrafo p ON p.id = o.paragrafo
UNION ALL
    SELECT r.data, 'card', x.secao, r.topico, r.segundos, r.nota, 'card:' || r.id
    FROM card_revisao r JOIN card k ON k.id = r.card JOIN questao_secao x ON x.questao = k.ref AND x.rank = 1
    WHERE k.tipo IN ('SP', 'IA')
UNION ALL
    SELECT DISTINCT r.data, 'card', p.secao, r.topico, r.segundos, r.nota, 'card:' || r.id
    FROM card_revisao r JOIN card k ON k.id = r.card AND k.tipo = 'AUDIO' JOIN trecho t ON t.id = k.trecho
    JOIN janela j ON j.chave = t.chave AND j.inicio < t.fim AND j.fim > t.inicio
    JOIN biblio_ouvido o ON o.janela = j.id JOIN biblio_paragrafo p ON p.id = o.paragrafo
UNION ALL
    SELECT e.data, 'giro', x.secao, e.topico, NULL, e.recall, 'giro:' || e.id
    FROM giro_evento e JOIN (SELECT DISTINCT topico, secao FROM topico_secao) x ON x.topico = e.topico
UNION ALL
    SELECT r.data, 'questao', x.secao, NULL, r.tempo_s, r.acerto, 'resposta:' || r.id
    FROM resposta r JOIN questao_secao x ON x.questao = r.questao AND x.rank = 1;
