from pydantic import BaseModel, Field

from organon.api.registry import OpContext, operation
from organon.corpus import cards, citations
from organon.ops.corpus import subject_db


class VerifyCitationIn(citations.CitationIn):
    subject_id: str


class PutUnitCardIn(cards.CardIn):
    subject_id: str


class GetUnitCardIn(BaseModel):
    subject_id: str
    unit_id: str = Field(min_length=1)


@operation("verify_citation", who={"agent"}, writes=False)
def verify_citation(body: VerifyCitationIn, context: OpContext) -> citations.CitationCheck:
    with subject_db(context.settings, body.subject_id) as conn:
        return citations.verify(conn, body.passage_id, body.quote)


@operation("put_unit_card", who={"agent"}, writes=True)
def put_unit_card(body: PutUnitCardIn, context: OpContext) -> cards.PutCardOut:
    with subject_db(context.settings, body.subject_id) as conn:
        return cards.put_unit_card(conn, body)


@operation("get_unit_card", who={"agent", "web"}, writes=False)
def get_unit_card(body: GetUnitCardIn, context: OpContext) -> cards.CardOut:
    with subject_db(context.settings, body.subject_id) as conn:
        return cards.get_unit_card(conn, body.unit_id)
