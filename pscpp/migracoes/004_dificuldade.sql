-- Dificuldade da turma do curso (Rasch 1PL), importada de desempenho/curso/dificuldade.json (scripts/dificuldade.py).
-- Previsto para o usuário = σ(θ + δ_tópico − b). fonte: 'turma' (% de acerto da turma), 'imputado_topico' (b médio da
-- obra|seção, da obra ou do item do edital, para questões sem dado da turma: simulados 95–148, IA) ou 'geral' (b médio de tudo).
CREATE TABLE IF NOT EXISTS dificuldade_questao(questao TEXT PRIMARY KEY, p_turma REAL, n_turma INTEGER,
    b REAL NOT NULL, b_ep REAL, fonte TEXT NOT NULL);
-- nivel: edital_n1 | edital | obra_secao (chave 'OBRA|secao' ou 'OBRA', a mesma do giro)
CREATE TABLE IF NOT EXISTS dificuldade_topico(nivel TEXT, chave TEXT, rotulo TEXT, n INTEGER, peso_prova REAL,
    p_turma REAL, b_medio REAL, acerto_usuario REAL, acerto_esperado REAL, delta REAL, delta_ep REAL, ganho_100q REAL,
    PRIMARY KEY(nivel, chave));
CREATE TABLE IF NOT EXISTS dificuldade_meta(chave TEXT PRIMARY KEY, valor TEXT);
