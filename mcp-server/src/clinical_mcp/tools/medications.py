from clinical_mcp.repositories import clinical as repo
from clinical_mcp.schemas import arguments as schema
from clinical_mcp.services.queries import Tool


TOOLS = (
    Tool(
        "get_patient_medications",
        "Consulta o histórico medicamentoso. Data de encerramento ausente não confirma uso atual.",
        schema.Medications,
        repo.MEDICATIONS,
    ),
)
