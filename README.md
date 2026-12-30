# DM2 Clinical Assistant

Aplicação acadêmica da FIAP para apoio à análise de pacientes com diabetes mellitus tipo 2 (DM2), utilizando dados sintéticos, PostgreSQL, ferramentas MCP e o modelo especializado Qwen V6 implantado no Hugging Face.

> Uso exclusivamente acadêmico. Os dados são sintéticos, não há validação clínica e nenhuma resposta deve ser usada como diagnóstico, prescrição ou decisão clínica autônoma.

## Pré-requisitos

- Docker Desktop com Docker Compose;
- acesso à internet na primeira construção das imagens;
- credenciais autorizadas do endpoint Hugging Face, caso queira executar inferência real.

## Executar em menos de cinco minutos

Na raiz do projeto:

```bash
cp .env.example .env
docker compose --profile assistant up -d --build dm2-clinical-assistant
```

Abra [http://127.0.0.1:8501](http://127.0.0.1:8501).

Confira o estado dos serviços:

```bash
docker compose --profile assistant ps
curl http://127.0.0.1:8501/_stcore/health
```

O healthcheck esperado do Streamlit é `ok`. O Compose cria os containers `dm2-clinical-postgres`, `dm2-clinical-mcp-http` e `dm2-clinical-assistant`.

## Configuração

O arquivo `.env` é local e está protegido pelo `.gitignore`. Nunca commite tokens ou credenciais reais. Use `.env.example` como modelo:

| Variável | Descrição |
| --- | --- |
| `POSTGRES_DB` | Nome do banco clínico. |
| `POSTGRES_USER` | Usuário administrador inicial do PostgreSQL. |
| `POSTGRES_PASSWORD` | Senha local do PostgreSQL. Substitua o placeholder em ambientes reais. |
| `MCP_DB_PASSWORD` | Senha do usuário somente-leitura usado pelo MCP. |
| `MCP_PATIENT_SCOPE` | `synthetic` para manter o escopo de dados sintéticos. |
| `ASSISTANT_PORT` | Porta local do Streamlit; padrão `8501`. |
| `MCP_URL` | URL interna do transporte MCP. |
| `HF_ENDPOINT_URL` | URL HTTPS do endpoint privado Hugging Face. |
| `HF_INFERENCE_TOKEN` | Token de inferência do Hugging Face. |
| `HF_HANDLER_OVERHEAD_TOKENS` | Reserva de tokens do handler; padrão `512`. |
| `OPENAI_API_KEY` | Opcional; habilita revisão textual OpenAI. |
| `OPENAI_REVIEW_MODEL` | Modelo usado na revisão OpenAI; padrão `gpt-4o-mini`. |

O PostgreSQL usa um volume chamado `dm2-clinical-assistant_postgres_data`, portanto reiniciar os containers não apaga os dados.

## Navegação da aplicação

- **Dashboard**: status MCP, Qwen V6, operações e latência;
- **Pacientes**: lista completa dos pacientes sintéticos autorizados e busca;
- **Prontuários**: cadastro, condições, medicamentos, alergias, exames, consultas e anotações;
- **Análise clínica**: inferência contextualizada ou direta, orçamento de tokens e execução automatizada LangGraph;
- **Histórico de análises**: respostas Qwen, refinamento opcional, revisão humana, decisão, comentário e auditoria da sessão.

O fluxo automatizado seleciona fontes autorizadas, recupera o paciente por MCP, monta o contexto, executa o Qwen V6, tenta refinar a redação com OpenAI quando configurada, aplica validações e encaminha o resultado para revisão humana. A resposta gerada nunca equivale automaticamente a uma aprovação clínica.

## Testes

Para executar os testes isolados em um ambiente virtual:

```bash
python3.13 -m venv /tmp/dm2-assistant-tests
/tmp/dm2-assistant-tests/bin/python -m pip install -r dm2-clinical-assistant/requirements.txt
/tmp/dm2-assistant-tests/bin/python dm2-clinical-assistant/install_tokenizer.py
(cd dm2-clinical-assistant && /tmp/dm2-assistant-tests/bin/python -m unittest discover -s tests -v)
```

O teste `smoke_mcp.py` é opt-in e requer o Compose ativo com o seed sintético:

```bash
docker compose --profile assistant exec -T dm2-clinical-assistant \
  python - < dm2-clinical-assistant/tests/smoke_mcp.py
```

## Parar e reiniciar

Parar os containers sem remover o volume de dados:

```bash
docker compose --profile assistant down
```

Subir novamente:

```bash
docker compose --profile assistant up -d dm2-clinical-assistant
```

Para apagar também o banco local e recriar o seed, use `down -v` conscientemente; essa operação remove o volume PostgreSQL e os dados persistidos.

## Problemas comuns

### Porta 5432 já está ocupada

Verifique quem está usando a porta:

```bash
lsof -nP -iTCP:5432 -sTCP:LISTEN
```

Pare o PostgreSQL/container antigo ou altere a publicação da porta no `docker-compose.yml`.

### `Erro MCP: DATABASE_UNAVAILABLE`

Confira se o PostgreSQL está saudável e se `MCP_DB_PASSWORD` é igual à senha do usuário leitor no volume existente:

```bash
docker compose --profile assistant ps
docker logs dm2-clinical-mcp-http
```

Se a senha foi alterada depois da criação do volume, sincronize a senha do usuário `clinical_mcp_reader` ou recrie o banco apenas se os dados puderem ser descartados.

### Endpoint Hugging Face indisponível

A aplicação e o MCP podem iniciar sem o endpoint configurado. Para inferência real, preencha `HF_ENDPOINT_URL` e `HF_INFERENCE_TOKEN`, reinicie o frontend e consulte a saúde no Dashboard.

## Estrutura principal

```text
dm2-clinical-assistant/  # Interface Streamlit e domínio de análise
mcp-server/              # Servidor MCP somente-leitura
database/                # Imagem, migrations e seed PostgreSQL
docker-compose.yml       # Orquestração local
```
