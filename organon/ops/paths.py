from pydantic import BaseModel, ConfigDict, Field, JsonValue

from organon.api.registry import OpContext, operation
from organon.paths import service
from organon.paths.validate import load_schema
from organon.store.paths import path_database
from organon.store.registry_file import RegistryFile


class GetPathSchemaInput(BaseModel):
    version: int


class GetPathSchemaOutput(BaseModel):
    model_config = ConfigDict(serialize_by_alias=True, validate_by_name=True)

    version: int
    json_schema: dict[str, JsonValue] = Field(alias="schema")


class PutPathInput(BaseModel):
    subject_id: str
    document: dict[str, JsonValue]
    base_version: int | None = None


class ListPathsInput(BaseModel):
    subject_id: str


class ListPathsOutput(BaseModel):
    paths: list[service.PathSummary]


class PathRefInput(BaseModel):
    subject_id: str
    path_id: str


class GetPathInput(PathRefInput):
    version: int | None = None


class SetActivePathOutput(BaseModel):
    subject_id: str
    path_id: str


class UpdatePathSettingsInput(PathRefInput, service.SettingsChange):
    pass


@operation("get_path_schema", who={"agent"}, writes=False)
def get_path_schema(body: GetPathSchemaInput) -> GetPathSchemaOutput:
    return GetPathSchemaOutput(version=body.version, json_schema=load_schema(body.version))


@operation("put_path", who={"agent"}, writes=True)
def put_path(body: PutPathInput, context: OpContext) -> service.PutResult:
    with path_database(context.settings.home, body.subject_id) as conn:
        return service.put_path(conn, body.document, body.base_version)


@operation("get_path", who={"agent", "web"}, writes=False)
def get_path(body: GetPathInput, context: OpContext) -> service.PathDetail:
    active = RegistryFile(context.settings.home).active()
    with path_database(context.settings.home, body.subject_id) as conn:
        return service.get_path(conn, body.subject_id, body.path_id, body.version, active)


@operation("list_paths", who={"agent", "web"}, writes=False)
def list_paths(body: ListPathsInput, context: OpContext) -> ListPathsOutput:
    active = RegistryFile(context.settings.home).active()
    with path_database(context.settings.home, body.subject_id) as conn:
        return ListPathsOutput(paths=service.list_paths(conn, body.subject_id, active))


@operation("set_active_path", who={"web"}, writes=True)
def set_active_path(body: PathRefInput, context: OpContext) -> SetActivePathOutput:
    with path_database(context.settings.home, body.subject_id) as conn:
        service.set_active_path(conn, body.path_id)
    RegistryFile(context.settings.home).set_active(body.subject_id, body.path_id)
    return SetActivePathOutput(subject_id=body.subject_id, path_id=body.path_id)


@operation("update_path_settings", who={"web"}, writes=True)
def update_path_settings(body: UpdatePathSettingsInput, context: OpContext) -> service.PathSettings:
    with path_database(context.settings.home, body.subject_id) as conn:
        return service.update_path_settings(conn, body.path_id, body)
