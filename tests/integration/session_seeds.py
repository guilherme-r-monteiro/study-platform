from dataclasses import dataclass
from typing import Any

from fastapi.testclient import TestClient

from tests.integration.corpus_api import add_markdown, call, new_subject, outline_leaves
from tests.integration.item_seeds import PATH_ID, put_path

SEED_LEAF_MIN_WORDS = 1000
SESSION_NOW = "2026-12-07T08:00:00-03:00"
QUOTE_PLACE = "En un lugar de la Mancha"
QUOTE_NAME = "de cuyo nombre no quiero acordarme"
QUOTE_TIME = "no ha mucho tiempo que vivía un hidalgo"


@dataclass(frozen=True)
class Seeded:
    subject_id: str
    leaves: list[str]
    passages: list[str]
    item_ids: list[str]


def _first_passage(client: TestClient, subject_id: str, unit_id: str) -> dict[str, Any]:
    unit = call(client, "get_unit", {"subject_id": subject_id, "unit_id": unit_id, "format": "passages"})
    return unit["passages"][0]


def seed_items(leaf1: str, leaf2: str, p1: str, p2: dict[str, Any]) -> list[dict[str, Any]]:
    quote2 = p2["text"][:30]
    return [
        {"type": "flashcard@1", "unit_id": leaf1, "body": {"front": "¿Dónde vivía el hidalgo?"},
         "answer": {"back": QUOTE_PLACE}, "citations": [{"passage_id": p1, "quote": QUOTE_PLACE}]},
        {"type": "flashcard@1", "unit_id": leaf1, "body": {"front": "¿Qué no quiere recordar el narrador?"},
         "answer": {"back": "El nombre del lugar"}, "citations": [{"passage_id": p1, "quote": QUOTE_NAME}]},
        {"type": "choice@1", "unit_id": leaf1,
         "body": {"prompt": "¿Cuándo vivía el hidalgo?",
                  "options": ["Hace mucho tiempo", "No hace mucho tiempo", "En el futuro"]},
         "answer": {"correct": [1]}, "citations": [{"passage_id": p1, "quote": QUOTE_TIME}]},
        {"type": "typed-answer@1", "unit_id": leaf1, "body": {"prompt": "Complete: En un lugar de la ..."},
         "answer": {"accepted": ["Mancha"]}, "citations": [{"passage_id": p1, "quote": QUOTE_PLACE}]},
        {"type": "flashcard@1", "unit_id": leaf2, "body": {"front": "Primeras palabras del capítulo 2"},
         "answer": {"back": quote2}, "citations": [{"passage_id": p2["passage_id"], "quote": quote2}]},
    ]


def seed_path_items(client: TestClient) -> Seeded:
    subject_id = new_subject(client, SEED_LEAF_MIN_WORDS)
    source_id, job = add_markdown(client, subject_id)
    assert job["state"] == "done", job
    leaf1, leaf2 = [leaf["unit_id"] for leaf in outline_leaves(client, subject_id, source_id)][:2]
    put_path(client, subject_id, [leaf1, leaf2])
    call(client, "set_active_path", {"subject_id": subject_id, "path_id": PATH_ID})
    p1 = _first_passage(client, subject_id, leaf1)["passage_id"]
    p2 = _first_passage(client, subject_id, leaf2)
    items = seed_items(leaf1, leaf2, p1, p2)
    added = call(client, "add_items", {"subject_id": subject_id, "path_id": PATH_ID, "items": items})
    return Seeded(subject_id, [leaf1, leaf2], [p1, p2["passage_id"]], added["item_ids"])


def seed_session(client: TestClient) -> Seeded:
    seeded = seed_path_items(client)
    call(client, "_test/clock", {"now": SESSION_NOW})
    prepared = call(client, "_test/prebuild", {"subject_id": seeded.subject_id, "path_id": PATH_ID})
    assert len(prepared["prepared_ids"]) == 2
    return seeded
