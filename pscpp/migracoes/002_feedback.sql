-- Contestação de questões. Uma questão contestada fica fora de todos os cálculos de acerto e da agenda
-- (questao_invalida, permanente). O comentário vai para a fila questao_feedback, que a skill de simulados lê
-- antes de gerar novas questões e marca como processado depois de agir.
CREATE TABLE IF NOT EXISTS questao_invalida(questao TEXT PRIMARY KEY, desde TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS questao_feedback(id INTEGER PRIMARY KEY AUTOINCREMENT, questao TEXT NOT NULL, texto TEXT NOT NULL,
    criado_em TEXT DEFAULT CURRENT_TIMESTAMP, processado_em TEXT, acao TEXT);
