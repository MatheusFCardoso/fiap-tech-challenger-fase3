from clinical_mcp.repositories import clinical as repo
from clinical_mcp.schemas import arguments as schema
from clinical_mcp.services.queries import Tool


TOOLS = (
    Tool(
        "get_patient_encounters",
        "Lista atendimentos, profissionais e especialidades por tipo e período.",
        schema.Encounters,
        repo.ENCOUNTERS,
    ),
)
