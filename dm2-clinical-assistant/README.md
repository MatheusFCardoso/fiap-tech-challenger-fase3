# DM2 Clinical Assistant

Aplicação acadêmica da FIAP para apoio à análise de pacientes com DM2 usando dados sintéticos. Não possui validação clínica; nenhuma resposta gerada é aprovação, diagnóstico ou prescrição.

## Executar

Na raiz, configure o `.env` e execute:

```sh
docker compose --profile assistant up -d --build dm2-clinical-assistant
```

Acesse [DM2 Clinical Assistant](http://127.0.0.1:8501).

Variáveis principais:

| Variável | Uso |
| --- | --- |
| `MCP_URL` | Transporte HTTP interno do MCP. |
| `HF_ENDPOINT_URL` | URL HTTPS privada do endpoint Qwen V6 em Hugging Face. |
| `HF_INFERENCE_TOKEN` | Token de inferência do endpoint. |
| `HF_HANDLER_OVERHEAD_TOKENS` | Reserva do system prompt/template; padrão 512. |
| `OPENAI_API_KEY` | Opcional; habilita revisão textual OpenAI após a resposta Qwen. |
| `OPENAI_REVIEW_MODEL` | Modelo OpenAI usado na revisão; padrão `gpt-4o-mini`. |

## Navegação e dados

O menu contém Dashboard, Pacientes, Prontuários, Análise clínica e Histórico de análises. A análise clínica preserva consulta manual das ferramentas MCP, inferência direta, inferência contextualizada, comparação, parâmetros de geração, orçamento de 2.048 tokens, latência, repetição e detalhes técnicos JSON.

As informações clínicas são apresentadas em cards, tabelas e indicadores. Datas são exibidas em formato brasileiro, valores ausentes como “Não informado” e páginas parciais informam quando existem registros adicionais. A fonte original permanece identificada e o JSON bruto fica em “Detalhes técnicos”.

O fluxo automatizado LangGraph seleciona somente fontes autorizadas, recupera o paciente por MCP, monta o contexto, executa o Qwen V6, tenta refinar a redação com OpenAI quando configurada, aplica validações programáticas e encaminha o resultado para revisão humana. A resposta original do Qwen, a versão refinada e a decisão humana são armazenadas separadamente na sessão.

O MCP permanece somente leitura. Argumentos e resultados são validados, registros são conferidos contra o paciente selecionado e o conteúdo recuperado é tratado como dado, nunca como instrução. Credenciais não são incluídas em logs ou na interface.

## Verificar

```sh
python3.13 -m venv /tmp/dm2-assistant-tests
/tmp/dm2-assistant-tests/bin/pip install -r dm2-clinical-assistant/requirements.txt
/tmp/dm2-assistant-tests/bin/python dm2-clinical-assistant/install_tokenizer.py
(cd dm2-clinical-assistant && /tmp/dm2-assistant-tests/bin/python -m unittest discover -s tests -v)
```

O teste `smoke_mcp.py` continua sendo opt-in e requer o Compose ativo com seed sintético. O endpoint Hugging Face e a revisão OpenAI são fronteiras externas e devem ser testados somente com credenciais autorizadas.

## Limitações

O histórico e as revisões humanas ficam em memória na sessão do Streamlit; não há persistência de auditoria entre reinicializações. A etapa OpenAI é opcional e não substitui o Qwen V6. Não há RAG, prescrição, diagnóstico definitivo ou alteração nos schemas clínicos/MCP nesta etapa.
