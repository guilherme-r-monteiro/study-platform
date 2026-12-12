from pathlib import Path

from pydantic import BaseModel, Field

from organon.api.registry import OpContext, operation
from organon.items import bank
from organon.items.validate import ItemIn
from organon.store.db import subject_dir
from organon.store.paths import path_database

MAX_ITEMS = 200
FILES_FOLDER = "files"


def _files_root(context: OpContext, subject_id: str) -> Path:
    return subject_dir(context.settings.home, subject_id) / FILES_FOLDER


class AddItemsInput(BaseModel):
    subject_id: str
    path_id: str
    items: list[ItemIn] = Field(min_length=1, max_length=MAX_ITEMS)


class ListItemsInput(bank.ItemFilter):
    subject_id: str


class ItemRefInput(BaseModel):
    subject_id: str
    item_id: str


class UpdateItemInput(ItemRefInput, bank.ItemChange):
    pass


class RetireItemInput(ItemRefInput):
    reason: str = Field(min_length=1, max_length=bank.MAX_REASON)


class PutNarrationInput(bank.Narration):
    subject_id: str


@operation("add_items", who={"agent"}, writes=True)
def add_items(body: AddItemsInput, context: OpContext) -> bank.AddedItems:
    with path_database(context.settings.home, body.subject_id) as conn:
        return bank.add_items(
            conn, body.path_id, body.items, context.settings.home, _files_root(context, body.subject_id)
        )


@operation("list_items", who={"agent", "web"}, writes=False)
def list_items(body: ListItemsInput, context: OpContext) -> bank.ItemList:
    with path_database(context.settings.home, body.subject_id) as conn:
        return bank.list_items(conn, body)


@operation("get_item", who={"agent", "web"}, writes=False)
def get_item(body: ItemRefInput, context: OpContext) -> bank.ItemDetail:
    with path_database(context.settings.home, body.subject_id) as conn:
        return bank.get_item(conn, body.item_id)


@operation("update_item", who={"agent"}, writes=True)
def update_item(body: UpdateItemInput, context: OpContext) -> bank.UpdatedItem:
    with path_database(context.settings.home, body.subject_id) as conn:
        return bank.update_item(
            conn, body.item_id, body, context.settings.home, _files_root(context, body.subject_id)
        )


@operation("retire_item", who={"agent"}, writes=True)
def retire_item(body: RetireItemInput, context: OpContext) -> bank.RetiredItem:
    with path_database(context.settings.home, body.subject_id) as conn:
        return bank.retire_item(conn, body.item_id, body.reason)


@operation("put_narration", who={"agent"}, writes=True)
def put_narration(body: PutNarrationInput, context: OpContext) -> bank.StoredNarration:
    with path_database(context.settings.home, body.subject_id) as conn:
        return bank.put_narration(conn, body)


@operation("get_item_source", who={"agent", "web"}, writes=False)
def get_item_source(body: ItemRefInput, context: OpContext) -> bank.ItemSource:
    with path_database(context.settings.home, body.subject_id) as conn:
        return bank.item_source(conn, body.subject_id, body.item_id)
