-- R5 · Agendamento FSRS por card. fsrs = JSON do Card da biblioteca fsrs; vence = ISO (UTC).
CREATE TABLE IF NOT EXISTS card_estado(card INTEGER PRIMARY KEY, fsrs TEXT, vence TEXT, estabilidade REAL,
    dificuldade REAL, revisoes INTEGER DEFAULT 0, ultima TEXT);
CREATE INDEX IF NOT EXISTS ix_card_estado_vence ON card_estado(vence);
-- familiaridade: 1 Não lembro · 2 Difícil · 3 Bom · 4 Fácil (data = hora local, como as respostas)
CREATE TABLE IF NOT EXISTS card_revisao(id INTEGER PRIMARY KEY AUTOINCREMENT, card INTEGER NOT NULL, data TEXT NOT NULL,
    nota INTEGER NOT NULL, segundos INTEGER, sessao INTEGER, topico INTEGER);
CREATE INDEX IF NOT EXISTS ix_card_revisao ON card_revisao(topico, data);
