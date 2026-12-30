from clinical_mcp.schemas import arguments as schema
from clinical_mcp.services.queries import Tool


TOOLS = (
    Tool(
        "search_patients",
        "Localiza pacientes autorizados por parte do nome ou do prontuário.",
        schema.Search,
    ),
    Tool(
        "get_patient",
        "Consulta o cadastro e a idade na data de referência.",
        schema.Patient,
    ),
    Tool(
        "get_patient_summary",
        "Resume registros existentes e indica seções sem dados.",
        schema.Patient,
    ),
)
