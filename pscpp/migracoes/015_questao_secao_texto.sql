-- questao_secao.questao era INTEGER, mas o id da questão é texto ("SP095-01"): a junção com questao/resposta não
-- usava índice (8 s por seção no leitor). Refeita com TEXT, mesmos dados; a vista `atividade` (014) depende dela e
-- é recriada igual.
DROP VIEW IF EXISTS atividade;
CREATE TABLE questao_secao_n(questao TEXT NOT NULL, secao INTEGER NOT NULL, rank INTEGER, score REAL,
    PRIMARY KEY(questao, secao));
INSERT INTO questao_secao_n SELECT CAST(questao AS TEXT), secao, rank, score FROM questao_secao;
DROP TABLE questao_secao;
ALTER TABLE questao_secao_n RENAME TO questao_secao;
CREATE INDEX IF NOT EXISTS ix_questao_secao_secao ON questao_secao(secao);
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
