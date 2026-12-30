from clinical_mcp.repositories import clinical as repo
from clinical_mcp.schemas import arguments as schema
from clinical_mcp.services.queries import Tool


TOOLS = (
    Tool(
        "get_patient_allergies",
        "Consulta alergias e intolerâncias. Uma lista vazia indica ausência de registros.",
        schema.Allergies,
        repo.ALLERGIES,
    ),
)
