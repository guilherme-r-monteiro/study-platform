-- Questão (SP/IA) → seções da bibliografia que a respondem: busca do enunciado + alternativa correta nos
-- parágrafos da mesma obra (FTS5/BM25), somada por seção. Mostrada no leitor da seção e usada na revisão.
CREATE VIRTUAL TABLE IF NOT EXISTS biblio_paragrafo_fts USING fts5(texto, content='biblio_paragrafo',
    content_rowid='id', tokenize='unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS questao_secao(questao INTEGER NOT NULL, secao INTEGER NOT NULL, rank INTEGER,
    score REAL, PRIMARY KEY(questao, secao));
CREATE INDEX IF NOT EXISTS ix_questao_secao_secao ON questao_secao(secao);
