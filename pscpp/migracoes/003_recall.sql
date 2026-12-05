-- Active recall registrado ao concluir um giro (principal critério do próximo intervalo).
-- recall: fração do tópico lembrada antes de revisar (0,2 · 0,4 · 0,6 · 0,8 · 1,0); avaliacao: dificil | bom | facil.
ALTER TABLE giro_evento ADD COLUMN recall REAL;
ALTER TABLE giro_evento ADD COLUMN avaliacao TEXT;
