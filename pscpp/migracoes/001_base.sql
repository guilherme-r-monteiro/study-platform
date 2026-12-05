-- Tabelas que já existiam (criadas por scripts/desempenho.py). IF NOT EXISTS: numa base nova elas nascem aqui.
CREATE TABLE IF NOT EXISTS edital(id TEXT PRIMARY KEY, materia TEXT, numero TEXT, titulo TEXT, pai TEXT,
    nivel INTEGER, ordem INTEGER, caminho TEXT);
CREATE TABLE IF NOT EXISTS questao(id TEXT PRIMARY KEY, origem TEXT, simulado INTEGER, numero INTEGER, texto TEXT,
    gabarito TEXT, referencia TEXT, comentario TEXT, obra TEXT, obra_planilha TEXT, secao TEXT, paginas TEXT,
    edital TEXT, edital_score REAL, edital_alt TEXT, edital_fonte TEXT);
CREATE TABLE IF NOT EXISTS resposta(id INTEGER PRIMARY KEY AUTOINCREMENT, questao TEXT, origem TEXT, ordem REAL,
    data TEXT, resposta TEXT, acerto REAL, status_revisao TEXT, nota TEXT, obs TEXT, slide TEXT,
    UNIQUE(questao, origem, data));
CREATE TABLE IF NOT EXISTS meta(chave TEXT PRIMARY KEY, valor TEXT);
CREATE TABLE IF NOT EXISTS pratica_questao(id TEXT PRIMARY KEY, simulado INTEGER, numero INTEGER, dados TEXT);
CREATE TABLE IF NOT EXISTS sessao(id INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT, ref TEXT, titulo TEXT, modo TEXT,
    questoes TEXT, inicio TEXT, fim TEXT);

-- Parâmetros do algoritmo (JSON). Vazio = valores padrão de pscpp/config.py.
CREATE TABLE IF NOT EXISTS parametro(chave TEXT PRIMARY KEY, valor TEXT, alterado_em TEXT DEFAULT CURRENT_TIMESTAMP);

-- Tópicos de giro: espelho da aba "Giro de Tópicos" (só leitura da planilha) + ligação com a obra/capítulo da base.
CREATE TABLE IF NOT EXISTS giro_topico(
    id INTEGER PRIMARY KEY,            -- número do tópico na planilha
    titulo TEXT NOT NULL, tipo TEXT, elegivel INTEGER, bibliografia INTEGER,
    giro INTEGER,                      -- giros feitos segundo a planilha
    ultimo TEXT,                       -- data do último giro segundo a planilha (ISO)
    proximo_planilha TEXT, minutos REAL, simulado_ia INTEGER,
    obra TEXT, capitulo TEXT, mapeamento TEXT,   -- como a obra foi achada: prefixo | pasta | manual
    importado_em TEXT);
CREATE TABLE IF NOT EXISTS giro_escala(giro INTEGER PRIMARY KEY, dias INTEGER);

-- Giros registrados na plataforma (somam-se aos da planilha)
CREATE TABLE IF NOT EXISTS giro_evento(id INTEGER PRIMARY KEY AUTOINCREMENT, topico INTEGER NOT NULL, data TEXT NOT NULL,
    sessao INTEGER, criado_em TEXT DEFAULT CURRENT_TIMESTAMP);

-- Sessões de estudo (por tópico de giro)
CREATE TABLE IF NOT EXISTS sessao_estudo(id INTEGER PRIMARY KEY AUTOINCREMENT, topico INTEGER, inicio TEXT NOT NULL,
    fim TEXT, segundos INTEGER, concluiu_giro INTEGER DEFAULT 0);

-- Agenda calculada (o último cálculo, com os números que o geraram)
CREATE TABLE IF NOT EXISTS agenda(calculado_em TEXT, dia TEXT, ordem INTEGER, topico INTEGER, giro INTEGER,
    intervalo INTEGER, acerto REAL, acerto_fonte TEXT, n INTEGER, peso REAL, atraso REAL, prioridade REAL);

-- Acervo: gravações e transcrições (feitas pelo faster-whisper, local)
CREATE TABLE IF NOT EXISTS gravacao(caminho TEXT PRIMARY KEY, pasta TEXT, nome TEXT, bytes INTEGER, mtime REAL,
    duracao_s REAL, topico INTEGER, visto_em TEXT);
CREATE TABLE IF NOT EXISTS transcricao(caminho TEXT PRIMARY KEY, modelo TEXT, idioma TEXT, texto TEXT,
    segmentos TEXT, segundos_processamento REAL, criado_em TEXT DEFAULT CURRENT_TIMESTAMP);

-- Progresso por obra (espelho da aba "Gestão da Bibliografia")
CREATE TABLE IF NOT EXISTS obra_progresso(bibliografia INTEGER PRIMARY KEY, descricao TEXT, paginas_total REAL,
    paginas_estudadas REAL, minutos_gravados REAL);

CREATE INDEX IF NOT EXISTS ix_resposta_questao ON resposta(questao);
CREATE INDEX IF NOT EXISTS ix_questao_obra ON questao(obra, secao);
CREATE INDEX IF NOT EXISTS ix_giro_evento ON giro_evento(topico, data);
