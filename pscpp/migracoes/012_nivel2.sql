-- Nível 2 confirmado: parágrafos da bibliografia (biblio_paragrafo) que uma transcrição de gravação cobre.
-- gravado = azul declarado no PPT ∪ ouvido pela transcrição (caracteres), por seção.
ALTER TABLE biblio_secao ADD COLUMN ouvido INTEGER DEFAULT 0;
ALTER TABLE biblio_secao ADD COLUMN gravado INTEGER DEFAULT 0;
UPDATE biblio_secao SET gravado = azul;
-- vetor de cada texto (parágrafo ou resumo de seção), pelo hash do texto: sobrevive à reimportação
CREATE TABLE IF NOT EXISTS biblio_vetor(hash TEXT PRIMARY KEY, vetor BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS biblio_ouvido(paragrafo INTEGER NOT NULL, janela INTEGER NOT NULL, cosseno REAL);
CREATE INDEX IF NOT EXISTS ix_biblio_ouvido_par ON biblio_ouvido(paragrafo);
CREATE INDEX IF NOT EXISTS ix_biblio_ouvido_jan ON biblio_ouvido(janela);
-- tópico do giro → seções da bibliografia: pelas gravações do tópico ('gravacao') e pelo título ('titulo')
CREATE TABLE IF NOT EXISTS topico_secao(topico INTEGER NOT NULL, secao INTEGER NOT NULL, origem TEXT NOT NULL,
    score REAL, PRIMARY KEY(topico, secao, origem));
CREATE INDEX IF NOT EXISTS ix_topico_secao_secao ON topico_secao(secao);
