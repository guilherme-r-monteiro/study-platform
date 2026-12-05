-- R2 · Gravação × bibliografia. trecho = id da passagem do livro no índice (indice/base.sqlite, tabela trechos).
-- cosseno: semelhança dos vetores (medida calibrada de "coberto"); rrf: fusão BM25 + cosseno; posicao: 0 = a melhor.
CREATE TABLE IF NOT EXISTS trecho_fonte(janela INTEGER NOT NULL, trecho INTEGER NOT NULL, obra TEXT, pagina INTEGER,
    rotulo TEXT, cosseno REAL, rrf REAL, posicao INTEGER, PRIMARY KEY(janela, trecho));
CREATE INDEX IF NOT EXISTS ix_trecho_fonte_trecho ON trecho_fonte(trecho, cosseno);
-- calibração: pares (janela, passagem) que o usuário conferiu na plataforma (ok = 1 sim, 0 não)
CREATE TABLE IF NOT EXISTS trecho_fonte_aval(janela INTEGER NOT NULL, trecho INTEGER NOT NULL, ok INTEGER NOT NULL,
    em TEXT, PRIMARY KEY(janela, trecho));
-- número com a mesma unidade na janela e na passagem, mas valor diferente (só sinal para conferir)
CREATE TABLE IF NOT EXISTS divergencia(janela INTEGER NOT NULL, trecho INTEGER NOT NULL, unidade TEXT,
    valor_janela REAL, valores_livro TEXT);
CREATE INDEX IF NOT EXISTS ix_divergencia ON divergencia(janela);
-- capítulo de cada passagem do livro (rótulo capítulo-página ou questão mais próxima que cita a página)
CREATE TABLE IF NOT EXISTS livro_trecho(trecho INTEGER PRIMARY KEY, obra TEXT, pagina INTEGER, rotulo TEXT, capitulo TEXT);
CREATE INDEX IF NOT EXISTS ix_livro_trecho ON livro_trecho(obra, capitulo);
-- etapas já feitas por gravação (fonte = R2, questao = R3, trecho = R4)
CREATE TABLE IF NOT EXISTS etapa_gravacao(chave TEXT NOT NULL, etapa TEXT NOT NULL, em TEXT, PRIMARY KEY(chave, etapa));
