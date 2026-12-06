CREATE VIEW source AS
SELECT 'ba:' || arquivo AS id, obra AS title, 'slides' AS type, 'pt' AS language, arquivo AS origin_path,
       NULL AS origin_url, importado_em AS entered_at, NULL AS sha256, NULL AS parent_id
FROM biblio_arquivo
UNION ALL
SELECT 'gr:' || caminho, nome, 'audio', 'pt', caminho, NULL, visto_em, NULL, NULL
FROM gravacao;

CREATE VIEW unit AS
SELECT 'bs:' || id AS id, 'ba:' || arquivo AS source_id, NULL AS parent_id, ordem AS ordinal, titulo AS title,
       'heading' AS structure_origin, CAST(chars / 6 AS INTEGER) AS words, 1 AS is_leaf, NULL AS retired_at
FROM biblio_secao;

CREATE VIEW passage AS
SELECT 'bp:' || id AS id, 'bs:' || secao AS unit_id, ordem AS ordinal, texto AS text, 0 AS ocr
FROM biblio_paragrafo;

CREATE VIEW item AS
SELECT 'questao:' || q.id AS id, NULL AS path_id, NULL AS unit_id, 'choice' AS type_id, 1 AS type_major,
       json_object('prompt', q.texto) AS body_json, json_object('key', q.gabarito) AS answer_json,
       CASE q.origem WHEN 'SP' THEN 'imported' WHEN 'IA' THEN 'agent' END AS origin,
       CASE WHEN q.id IN (SELECT questao FROM questao_invalida) THEN 'flagged' ELSE 'active' END AS status
FROM questao AS q;

CREATE VIEW item_schedule AS
SELECT 'card:' || card AS item_id, fsrs AS fsrs_json, vence AS due, estabilidade AS stability,
       dificuldade AS difficulty, revisoes AS reps, NULL AS lapses, ultima AS last_review
FROM card_estado;

CREATE VIEW input AS
SELECT 'resposta:' || r.id AS id, CASE WHEN r.sessao IS NULL THEN NULL ELSE 'sessao:' || r.sessao END AS session_id,
       'questao:' || r.questao AS item_id, 'answer' AS kind,
       CASE WHEN r.origem = 'planilha'
                 OR r.sessao IN (SELECT id FROM sessao WHERE tipo = 'simulado') THEN 'test'
            ELSE 'practice' END AS context,
       json_object('answer', r.resposta) AS content_json, r.data AS started_at, r.tempo_s AS seconds
FROM resposta AS r;

CREATE VIEW session AS
SELECT 'sessao_estudo:' || id AS id, inicio AS started_at, fim AS ended_at, segundos AS active_seconds
FROM sessao_estudo;

CREATE VIEW pa_grade AS
SELECT 'resposta:' || id AS id, 'resposta:' || id AS input_id, 'rule' AS grader, acerto AS score,
       CASE WHEN acerto >= 1 THEN 3 WHEN acerto <= 0 THEN 1 ELSE 2 END AS rating
FROM resposta;

CREATE VIEW pa_item_flag AS
SELECT 'qi:' || questao AS id, 'questao:' || questao AS item_id, 'invalid' AS reason, desde AS flagged_at,
       NULL AS handled_at, NULL AS action
FROM questao_invalida
UNION ALL
SELECT 'qf:' || id, 'questao:' || questao, texto, criado_em, processado_em, acao
FROM questao_feedback;

CREATE VIEW pa_plan_day AS
SELECT calculado_em AS computed_at, dia AS day, ordem AS ordinal, 'topic_cycle' AS task_kind,
       'topico:' || topico AS ref_id, NULL AS minutes,
       json_object('giro', giro, 'intervalo', intervalo, 'prioridade', prioridade) AS reason_json
FROM agenda;
