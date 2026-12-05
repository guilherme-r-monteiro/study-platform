-- R3 · Gravação × questões. score = cosseno entre (enunciado + alternativa correta) e a janela da gravação;
-- só as 3 melhores janelas por questão, com cosseno ≥ 0,45. "Cobre" = score ≥ limite_questao (parametro/config).
CREATE TABLE IF NOT EXISTS questao_trecho(questao TEXT NOT NULL, janela INTEGER NOT NULL, score REAL,
    PRIMARY KEY(questao, janela));
CREATE INDEX IF NOT EXISTS ix_questao_trecho_janela ON questao_trecho(janela);
-- passagens do livro (índice, tabela trechos) que respondem a questão: 3 melhores da obra da questão
CREATE TABLE IF NOT EXISTS questao_passagem(questao TEXT NOT NULL, trecho INTEGER NOT NULL, obra TEXT, pagina INTEGER,
    rotulo TEXT, cosseno REAL, rrf REAL, PRIMARY KEY(questao, trecho));
