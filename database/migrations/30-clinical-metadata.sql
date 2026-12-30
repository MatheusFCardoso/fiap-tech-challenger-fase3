BEGIN;

DO $migration$
DECLARE
    clinical_table text;
BEGIN
    FOREACH clinical_table IN ARRAY ARRAY[
        'patients', 'practitioners', 'encounters', 'conditions',
        'medications', 'procedures', 'allergies', 'clinical_notes',
        'exam_orders', 'observations'
    ]
    LOOP
        EXECUTE format(
            'ALTER TABLE clinical.%I
                ADD COLUMN source_system text,
                ADD COLUMN source_record_key text,
                ADD COLUMN is_synthetic boolean,
                ADD COLUMN created_at timestamptz,
                ADD COLUMN updated_at timestamptz',
            clinical_table
        );

        -- Preserve unknown timestamps on existing rows.
        EXECUTE format(
            'ALTER TABLE clinical.%I
                ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP,
                ALTER COLUMN updated_at SET DEFAULT CURRENT_TIMESTAMP',
            clinical_table
        );
    END LOOP;
END;
$migration$;

COMMIT;
