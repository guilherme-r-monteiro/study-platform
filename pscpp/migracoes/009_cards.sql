-- R4 · Trechos de áudio (30–120 s, cortados por mudança de assunto) e cards.
-- frente_tipo: questao (frente = id da questão que o trecho responde) | lacuna (frase do livro com ____) | explique
CREATE TABLE IF NOT EXISTS trecho(id INTEGER PRIMARY KEY AUTOINCREMENT, chave TEXT NOT NULL, inicio REAL NOT NULL,
    fim REAL NOT NULL, texto TEXT, topico INTEGER, obra TEXT, capitulo TEXT,
    livro_trecho INTEGER, pagina INTEGER, rotulo TEXT, cosseno_livro REAL,   -- melhor passagem do livro (R2)
    questoes TEXT,                                                          -- até 5 questões que o trecho responde (R3)
    frente_tipo TEXT, frente TEXT, UNIQUE(chave, inicio));
CREATE INDEX IF NOT EXISTS ix_trecho_topico ON trecho(topico);
CREATE INDEX IF NOT EXISTS ix_trecho_obra ON trecho(obra, capitulo);
-- card: SP / IA (ref = id da questão) ou AUDIO (ref = "chave|início|fim"; trecho = id atual em `trecho`).
-- ativo = 0: o trecho sumiu (transcrição refeita), o histórico de revisão fica.
CREATE TABLE IF NOT EXISTS card(id INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT NOT NULL, ref TEXT NOT NULL,
    trecho INTEGER, topico INTEGER, obra TEXT, capitulo TEXT, ativo INTEGER DEFAULT 1,
    criado_em TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(tipo, ref));
