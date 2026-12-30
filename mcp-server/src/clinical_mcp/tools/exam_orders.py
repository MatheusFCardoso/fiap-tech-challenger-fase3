from clinical_mcp.repositories import clinical as repo
from clinical_mcp.schemas import arguments as schema
from clinical_mcp.services.queries import Tool


TOOLS = (
    Tool(
        "get_exam_orders",
        "Consulta solicitações de exames por status e período da solicitação.",
        schema.Orders,
        repo.ORDERS,
    ),
)
