from clinical_mcp.repositories import clinical as repo
from clinical_mcp.schemas import arguments as schema
from clinical_mcp.services.queries import Tool


TOOLS = (
    Tool(
        "get_patient_conditions",
        "Consulta as condições registradas por situação clínica e código.",
        schema.Conditions,
        repo.CONDITIONS,
    ),
)
