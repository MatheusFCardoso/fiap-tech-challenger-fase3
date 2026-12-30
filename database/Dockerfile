FROM pgvector/pgvector:1.0.0-pg17-trixie

COPY init-vector.sql /docker-entrypoint-initdb.d/10-vector.sql
COPY migrations/*.sql /docker-entrypoint-initdb.d/
COPY seeds/seed_clinical_v1.sql /docker-entrypoint-initdb.d/40-seed-clinical-v1.sql
