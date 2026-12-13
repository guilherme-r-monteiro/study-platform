from pydantic import BaseModel

from organon import clock
from organon.api.registry import OpContext, operation
from organon.plugins.core import require_path
from organon.progress.summary import GetProgressOutput, path_progress
from organon.store.paths import path_database


class GetProgressInput(BaseModel):
    subject_id: str
    path_id: str


@operation("get_progress", who={"web", "agent"}, writes=False)
def get_progress(body: GetProgressInput, context: OpContext) -> GetProgressOutput:
    now = clock.now()
    with path_database(context.settings.home, body.subject_id) as conn:
        require_path(conn, body.path_id)
        return path_progress(conn, body.path_id, now)
