-- Gravação feita no leitor em cima de uma seção: ligação direta (sem adivinhar pela transcrição).
-- Regravar cria uma linha nova (substitui = a anterior, que fica com ativa = 0; o arquivo antigo nunca é apagado).
-- obra/titulo_secao guardam a seção por nome, para religar se a bibliografia for reimportada (ids mudam).
CREATE TABLE IF NOT EXISTS gravacao_secao(id INTEGER PRIMARY KEY AUTOINCREMENT, caminho TEXT NOT NULL, secao INTEGER NOT NULL,
    obra TEXT, titulo_secao TEXT, topico INTEGER, criado_em TEXT NOT NULL, segundos REAL, substitui INTEGER,
    ativa INTEGER NOT NULL DEFAULT 1, nota TEXT);
CREATE INDEX IF NOT EXISTS ix_gravacao_secao ON gravacao_secao(secao, ativa);
