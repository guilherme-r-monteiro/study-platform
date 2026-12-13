#!/usr/bin/env python3
import importlib.util
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
BASE_BUILDER = REPO_ROOT / "tools" / "fixtures" / "build_legacy_db.py"
SESSIONS = (("simulado", "S223"), ("pratica", "532"))
READINGS = 2
WINDOWS = 2
SECTION_LINKS = (("q1", 1), ("q2", 1), ("q3", 2), ("q4", 3), ("q5", 4))
REVIEW_CARD = 3
REVIEWS = 2


def _base_builder():
    spec = importlib.util.spec_from_file_location("base_legacy_builder", BASE_BUILDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _insert_sessions(conn: sqlite3.Connection) -> None:
    conn.executemany(
        "INSERT INTO sessao (tipo, ref, titulo, modo, questoes, inicio, fim) VALUES (?, ?, ?, 'prova', '[\"q1\"]', "
        "'2026-11-05 08:00:00', '2026-11-05 09:00:00')",
        [(kind, ref, f"Sessão {ref}") for kind, ref in SESSIONS],
    )
    conn.execute(
        "UPDATE resposta SET sessao = (SELECT id FROM sessao WHERE tipo = 'pratica') WHERE origem = 'web' AND questao = 'q2'"
    )
    conn.executemany(
        "INSERT INTO leitura (quando, secao, segundos, topico) VALUES (?, ?, 120, 532)",
        [(f"2026-11-0{n + 1} 10:00:00", n + 1) for n in range(READINGS)],
    )


def _insert_reviews(conn: sqlite3.Connection) -> None:
    conn.executemany("INSERT INTO questao_secao (questao, secao, rank) VALUES (?, ?, 1)", SECTION_LINKS)
    conn.execute("INSERT INTO card (id, tipo, ref, topico, criado_em) VALUES (?, 'SP', 'q1', 532, '2026-11-03')", (REVIEW_CARD,))
    conn.executemany(
        "INSERT INTO card_revisao (card, data, nota, segundos, sessao, topico) VALUES (?, ?, ?, 20, NULL, 532)",
        [(REVIEW_CARD, f"2026-12-0{n + 1}T10:00:00", n + 2) for n in range(REVIEWS)],
    )


def _insert_windows(conn: sqlite3.Connection) -> None:
    conn.executemany(
        "INSERT INTO janela (chave, inicio, fim, texto) VALUES ('532 - arte naval|1000', ?, ?, ?)",
        [(45.0 * n, 45.0 * n + 45.5, f"Trecho {n}") for n in range(WINDOWS)],
    )


def build(out: Path) -> None:
    _base_builder().build(out)
    conn = sqlite3.connect(out)
    try:
        _insert_sessions(conn)
        _insert_reviews(conn)
        _insert_windows(conn)
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
