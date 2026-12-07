from pydantic import BaseModel

from organon.api.registry import OpContext, operation
from organon.store.registry_file import RegistryFile


class GetActiveInput(BaseModel):
    pass


class GetActiveOutput(BaseModel):
    subject_id: str | None = None
    path_id: str | None = None


@operation("get_active", who={"web"}, writes=False)
def get_active(body: GetActiveInput, context: OpContext) -> GetActiveOutput:
    registry = RegistryFile(context.settings.home)
    active = registry.active()
    if active is not None:
        return GetActiveOutput(subject_id=active.subject_id, path_id=active.path_id)
    subjects = registry.subjects()
    if subjects:
        return GetActiveOutput(subject_id=subjects[0].subject_id)
    return GetActiveOutput()
