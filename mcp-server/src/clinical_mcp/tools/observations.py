from clinical_mcp.repositories import clinical as repo
from clinical_mcp.schemas import arguments as schema
from clinical_mcp.services.queries import Tool


TOOLS = (
    Tool(
        "get_lab_results",
        "Consulta exclusivamente observações laboratoriais, sem classificação dos valores.",
        schema.Labs,
        repo.LABS,
    ),
    Tool(
        "get_observation_history",
        "Retorna a série cronológica de uma observação por código, em ordem crescente.",
        schema.History,
        repo.HISTORY,
    ),
    Tool(
        "get_patient_lab_trends",
        "Compara os dois resultados numéricos laboratoriais mais recentes por série. "
        "Retorna a direção e as diferenças aritméticas, inclusive motivos de incomparabilidade.",
        schema.LabTrends,
    ),
)
