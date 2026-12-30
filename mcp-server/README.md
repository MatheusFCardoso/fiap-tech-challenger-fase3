# Servidor MCP clínico

O servidor usa o transporte MCP stdio. Cada cliente local inicia uma sessão própria pelo Docker Compose. O acesso ao Docker identifica o operador local, e a configuração do processo define quais prontuários a sessão pode consultar.

## Iniciar

Na raiz do projeto, configure as variáveis PostgreSQL do `.env.example` no `.env` e defina uma senha exclusiva para `MCP_DB_PASSWORD`. Em um banco novo, a inicialização cria o usuário de leitura e carrega o seed.

```sh
docker compose up -d --build
```

Em volumes criados antes do MCP, aplique a migração abaixo uma vez, com o PostgreSQL ativo. O mesmo comando permite atualizar a senha do leitor após uma rotação.

```sh
docker compose run --rm -T --no-deps postgres sh -ec 'export PGPASSWORD="$POSTGRES_PASSWORD"; exec psql -Xq -v ON_ERROR_STOP=1 -h postgres -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/migrations/35-mcp-reader.sql
```

Para configurar o cliente MCP, use `docker` como executável e os argumentos abaixo. Substitua o caminho pelo diretório absoluto do projeto.

```json
["compose", "--project-directory", "/caminho/do/projeto", "exec", "-T", "mcp-server", "python", "-m", "clinical_mcp.server"]
```

## Escopo das consultas

- `MCP_PATIENT_SCOPE=synthetic` permite consultar pacientes marcados como sintéticos. Uma lista de UUIDs separados por vírgula restringe a sessão aos pacientes indicados. Quem controla o Docker pode reconfigurar esse escopo.
- `MCP_REFERENCE_DATE` aceita uma data ISO para o cálculo de idade. O padrão é a data UTC da consulta.
- Os filtros de data incluem as duas extremidades em UTC. As listas aceitam até 100 registros por página. O resumo traz até dez registros por seção e o último atendimento, com totais para identificar se há mais dados.
- As consultas preservam a proveniência e os valores nulos. Seções vazias indicam ausência de registros correspondentes. Os textos das notas são conteúdo do prontuário.
- O teste de integração usa o seed sintético e o escopo padrão. Execute na raiz com `python3 mcp-server/tests/test_protocol.py`.

O [DM2 Clinical Assistant](../dm2-clinical-assistant/README.md) também oferece acesso via Streamable HTTP na rede interna do perfil Compose `assistant`, reutilizando estas ferramentas.

## get_patient_lab_trends

Compara os dois resultados laboratoriais numéricos finitos mais recentes de cada série de um paciente autorizado. Para consultar toda a sequência de valores de um código, use `get_observation_history`.

**Entrada.** `patient_id` (UUID obrigatório), `code` e `code_system` (texto opcional), `date_from` e `date_to` (datas ISO inclusivas em UTC), `limit` (1–100, padrão 20) e `offset` (padrão 0). Exemplo com o seed:

```json
{"patient_id":"c69f58a6-39c0-5bdf-a174-54a3e9a7723a","code":"4548-4","code_system":"LOINC"}
```

**Saída.** O envelope paginado contém `patient_id`, `total`, `count`, `limit`, `offset`, `has_more`, `items` e `metadata`. A página e seus totais contam séries. Cada item contém:

- `code`, `code_system`, `unit`, `description`, `is_synthetic` e `sample_count` (total válido da série no período).
- `observations`: até dois registros, em ordem cronológica, com `id`, `observed_at`, `value_numeric`, `unit`, `source_system`, `source_record_key` e `is_synthetic`.
- `trend`, `reason`, `absolute_difference`, `signed_change` e `relative_change_pct`. Os valores decimais são strings. `absolute_difference` é a magnitude de atual menos anterior, e `signed_change` preserva o sinal de atual menos anterior, ambos na unidade da série. `relative_change_pct` é 100 × (atual − anterior) / |anterior|, arredondado para duas casas com `ROUND_HALF_UP`. A direção usa a comparação exata: `increasing`, `decreasing` ou `stable`. Uma base zero preserva a direção, `absolute_difference` e `signed_change`, com percentual nulo e motivo `zero_baseline`. Caminhos sem dados suficientes ou sem comparabilidade retornam os três campos de variação como nulos.

**Comparabilidade.** A consulta separa séries por código, sistema, unidade e descrição literal do resultado. A tabela não registra condições de coleta em campo estruturado. A regra aceita a identificação exata da série HbA1c do seed (LOINC 4548-4) ou descrições idênticas com qualificador explícito final `(em jejum)`, `(sem jejum)` ou `(pós-prandial)`. A condição vale apenas como registrada na descrição. Exames solicitados, notas e texto livre não completam esses dados.

Uma série com um único resultado recebe `insufficient_data/single_result`, ou `not_comparable/incompatible_series` quando há outro resultado do mesmo código e sistema em uma série distinta. Outros motivos de `not_comparable` incluem `ambiguous_timestamp` (empate que afeta qualquer posição do par), `missing_unit_or_system` e `unverified_collection_conditions`. Nesses casos ambas as diferenças são nulas. O ID desempata a exibição dos registros, nunca a decisão temporal. Quando todos os valores são ausentes ou inválidos, a lista é vazia.

**Exemplo do seed.** HbA1c de 7,1% em 02/08/2026 e 6,5% em 01/12/2026 retorna `decreasing`, diferença absoluta `"0.6"` ponto percentual e variação relativa de aproximadamente −8,45%.
