#!/usr/bin/env python3
import os
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FILES = (("slides/a.pptx", "Arte Naval"), ("slides/b.pptx", "Manobra"))
SECTIONS_PER_FILE = 2
PARAGRAPHS_PER_SECTION = 3
QUESTIONS = (("q1", "SP"), ("q2", "SP"), ("q3", "SP"), ("q4", "IA"), ("q5", "IA"))
SHEET_ANSWERS = (("q1", 1.0), ("q2", 0.0), ("q3", 1.0), ("q4", 0.0), ("q5", 1.0))
WEB_ANSWERS = (("q1", 0.0), ("q2", 1.0), ("q4", 1.0))
INVALID_QUESTION = "q3"
STUDY_SESSIONS = 3
AGENDA_ROWS = 4
CYCLE_EVENTS = 3
CARDS = 2


def _insert_sources(conn: sqlite3.Connection) -> None:
    conn.executemany(
        "INSERT INTO biblio_arquivo (arquivo, pasta, obra, importado_em) VALUES (?, 'slides', ?, '2026-11-01 10:00:00')",
        FILES,
    )
    conn.execute(
        "INSERT INTO gravacao (caminho, pasta, nome, bytes, duracao_s, topico, visto_em) "
        "VALUES ('C:/A/532 - Arte Naval.m4a', 'C:/A', '532 - Arte Naval', 1000, 60, 532, '2026-11-02 10:00:00')"
    )


def _insert_units(conn: sqlite3.Connection) -> None:
    section_id = 0
    for arquivo, obra in FILES:
        for order in range(SECTIONS_PER_FILE):
            section_id += 1
            conn.execute(
                "INSERT INTO biblio_secao (id, arquivo, obra, titulo, ordem, chars) VALUES (?, ?, ?, ?, ?, ?)",
                (section_id, arquivo, obra, f"{obra} {order + 1}", order, 600 * section_id),
            )
            conn.executemany(
                "INSERT INTO biblio_paragrafo (secao, ordem, texto) VALUES (?, ?, ?)",
                [(section_id, p, f"Texto {section_id}.{p}") for p in range(PARAGRAPHS_PER_SECTION)],
            )


def _insert_items(conn: sqlite3.Connection) -> None:
    conn.executemany(
        "INSERT INTO questao (id, origem, texto, gabarito) VALUES (?, ?, ?, 'A')",
        [(qid, origin, f"Pergunta {qid}") for qid, origin in QUESTIONS],
    )
    conn.executemany(
        "INSERT INTO resposta (questao, origem, data, resposta, acerto, tempo_s) VALUES (?, 'planilha', ?, 'A', ?, 60)",
        [(qid, f"2026-11-1{n}", score) for n, (qid, score) in enumerate(SHEET_ANSWERS)],
    )
    conn.executemany(
        "INSERT INTO resposta (questao, origem, data, resposta, acerto, tempo_s) VALUES (?, 'web', ?, 'B', ?, 30)",
        [(qid, f"2026-11-2{n}", score) for n, (qid, score) in enumerate(WEB_ANSWERS)],
    )
    conn.execute("INSERT INTO questao_invalida (questao, desde) VALUES (?, '2026-11-25 10:00:00')", (INVALID_QUESTION,))
    conn.execute(
        "INSERT INTO questao_feedback (questao, texto, criado_em) VALUES ('q2', 'gabarito errado', '2026-11-26 10:00:00')"
    )


def _insert_cards(conn: sqlite3.Connection) -> None:
    for n in range(1, CARDS + 1):
        conn.execute("INSERT INTO card (id, tipo, ref, criado_em) VALUES (?, 'audio', ?, '2026-11-01')", (n, f"ref{n}"))
        conn.execute(
            "INSERT INTO card_estado (card, fsrs, vence, estabilidade, dificuldade, revisoes, ultima) "
            "VALUES (?, '{}', '2026-12-10', 2.5, 5.0, 1, '2026-12-01')",
            (n,),
        )


def _insert_study(conn: sqlite3.Connection) -> None:
    conn.executemany(
        "INSERT INTO sessao_estudo (topico, inicio, fim, segundos) VALUES (532, ?, ?, 1800)",
        [(f"2026-11-0{n + 1} 08:00:00", f"2026-11-0{n + 1} 08:30:00") for n in range(STUDY_SESSIONS)],
    )
    conn.executemany(
        "INSERT INTO agenda (calculado_em, dia, ordem, topico, giro, intervalo, prioridade) "
        "VALUES ('2026-12-01 06:00:00', ?, ?, ?, 2, 7, 1.5)",
        [(f"2026-12-0{n + 1}", n, 530 + n) for n in range(AGENDA_ROWS)],
    )
    conn.executemany(
        "INSERT INTO giro_evento (topico, data, criado_em, recall, avaliacao) VALUES (532, ?, ?, 0.8, 'bom')",
        [(f"2026-11-0{n + 1}", f"2026-11-0{n + 1} 09:00:00") for n in range(CYCLE_EVENTS)],
    )


def build(out: Path) -> None:
    out.unlink(missing_ok=True)
    os.environ["PSCPP_DB"] = str(out)
    sys.path.insert(0, str(REPO_ROOT))
    from pscpp import db

    conn = db.conectar()
    try:
        db.migrar(conn)
        _insert_sources(conn)
        _insert_units(conn)
        _insert_items(conn)
        _insert_cards(conn)
        _insert_study(conn)
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
