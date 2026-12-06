from organon.api.registry import OpContext, operation
from organon.corpus import intake
from organon.corpus.models import AddSourceIn, AddSourceOut, ListSourcesIn, ListSourcesOut


@operation("add_source", who={"agent"}, writes=True)
def add_source(body: AddSourceIn, context: OpContext) -> AddSourceOut:
    return intake.add_source(body, context.settings, context.runner)


@operation("list_sources", who={"agent", "web"}, writes=False)
def list_sources(body: ListSourcesIn, context: OpContext) -> ListSourcesOut:
    return intake.list_sources(body, context.settings)
