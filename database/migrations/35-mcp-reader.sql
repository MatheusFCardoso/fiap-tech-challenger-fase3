-- The postgres service supplies the reader secret for new and existing volumes.
\getenv reader_password MCP_DB_PASSWORD
BEGIN;
SELECT 'CREATE ROLE clinical_mcp_reader LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'clinical_mcp_reader')
\gexec
ALTER ROLE clinical_mcp_reader PASSWORD :'reader_password';
ALTER ROLE clinical_mcp_reader SET default_transaction_read_only = on;
GRANT USAGE ON SCHEMA clinical TO clinical_mcp_reader;
GRANT SELECT ON clinical.patients, clinical.conditions, clinical.medications,
    clinical.allergies, clinical.encounters, clinical.practitioners, clinical.procedures,
    clinical.observations, clinical.clinical_notes, clinical.exam_orders TO clinical_mcp_reader;
COMMIT;
