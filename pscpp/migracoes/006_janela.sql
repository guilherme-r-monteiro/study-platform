-- R1 · Janelas das transcrições (~45 s, passo de 30 s), uma lista por gravação única (chave = nome minúsculo|bytes:
-- as cópias em pastas datadas têm a mesma chave). Texto e vetores também vão para o índice de busca
-- (indice/base.sqlite, tabela gravacao_trechos, tipo='gravacao'), chaveados por (chave, inicio).
CREATE TABLE IF NOT EXISTS janela(id INTEGER PRIMARY KEY AUTOINCREMENT, chave TEXT NOT NULL, inicio REAL NOT NULL,
    fim REAL NOT NULL, texto TEXT NOT NULL, UNIQUE(chave, inicio));
-- o que o job já processou: transcrito_em diferente = transcrição refeita, as janelas são recalculadas
CREATE TABLE IF NOT EXISTS janela_gravacao(chave TEXT PRIMARY KEY, transcrito_em TEXT, janelas INTEGER,
    processado_em TEXT);
CREATE INDEX IF NOT EXISTS ix_gravacao_chave ON gravacao(lower(nome), bytes);
-- uma linha por gravação única: gid = rowid usado por /api/gravacoes/{gid}/audio
CREATE VIEW IF NOT EXISTS gravacao_unica AS
    SELECT lower(nome) || '|' || bytes AS chave, MAX(rowid) AS gid, nome, bytes, MAX(duracao_s) AS duracao_s,
           MAX(topico) AS topico, MAX(obra) AS obra, MAX(vinculo) AS vinculo
    FROM gravacao GROUP BY lower(nome), bytes;
