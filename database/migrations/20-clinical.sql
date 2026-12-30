BEGIN;

CREATE SCHEMA IF NOT EXISTS clinical;

CREATE TABLE clinical.patients (
    id UUID PRIMARY KEY,
    external_id VARCHAR(100),
    medical_record_number VARCHAR(30) NOT NULL UNIQUE,
    full_name VARCHAR(200) NOT NULL,
    birth_date DATE,
    sex VARCHAR(20),
    deceased_at DATE
);

CREATE TABLE clinical.practitioners (
    id UUID PRIMARY KEY,
    external_id VARCHAR(100),
    full_name VARCHAR(200) NOT NULL,
    registration_number VARCHAR(30) UNIQUE,
    specialty VARCHAR(100),
    profession VARCHAR(50),
    is_active BOOLEAN NOT NULL
);

CREATE TABLE clinical.encounters (
    id UUID PRIMARY KEY,
    external_id VARCHAR(100),
    patient_id UUID NOT NULL REFERENCES clinical.patients (id),
    practitioner_id UUID REFERENCES clinical.practitioners (id),
    encounter_type VARCHAR(50) NOT NULL,
    status VARCHAR(30),
    code VARCHAR(50),
    description TEXT,
    reason_code VARCHAR(50),
    reason_description TEXT,
    started_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ
);

CREATE TABLE clinical.conditions (
    id UUID PRIMARY KEY,
    patient_id UUID NOT NULL REFERENCES clinical.patients (id),
    encounter_id UUID REFERENCES clinical.encounters (id),
    code VARCHAR(50) NOT NULL,
    code_system VARCHAR(30),
    description TEXT NOT NULL,
    clinical_status VARCHAR(30),
    started_on DATE NOT NULL,
    ended_on DATE
);

CREATE TABLE clinical.medications (
    id UUID PRIMARY KEY,
    patient_id UUID NOT NULL REFERENCES clinical.patients (id),
    encounter_id UUID REFERENCES clinical.encounters (id),
    code VARCHAR(50) NOT NULL,
    code_system VARCHAR(30),
    description TEXT NOT NULL,
    dosage VARCHAR(100),
    frequency VARCHAR(100),
    administration_route VARCHAR(50),
    dispenses INTEGER,
    reason_code VARCHAR(50),
    reason_description TEXT,
    status VARCHAR(30),
    started_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ
);

CREATE TABLE clinical.procedures (
    id UUID PRIMARY KEY,
    patient_id UUID NOT NULL REFERENCES clinical.patients (id),
    encounter_id UUID REFERENCES clinical.encounters (id),
    practitioner_id UUID REFERENCES clinical.practitioners (id),
    code VARCHAR(50) NOT NULL,
    code_system VARCHAR(30),
    description TEXT NOT NULL,
    reason_code VARCHAR(50),
    reason_description TEXT,
    status VARCHAR(30),
    performed_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ
);

CREATE TABLE clinical.allergies (
    id UUID PRIMARY KEY,
    patient_id UUID NOT NULL REFERENCES clinical.patients (id),
    encounter_id UUID REFERENCES clinical.encounters (id),
    code VARCHAR(50) NOT NULL,
    code_system VARCHAR(30),
    substance VARCHAR(200) NOT NULL,
    allergy_type VARCHAR(30),
    category VARCHAR(30),
    reactions JSONB,
    clinical_status VARCHAR(30),
    started_on DATE NOT NULL,
    ended_on DATE
);

CREATE TABLE clinical.clinical_notes (
    id UUID PRIMARY KEY,
    patient_id UUID NOT NULL REFERENCES clinical.patients (id),
    encounter_id UUID REFERENCES clinical.encounters (id),
    practitioner_id UUID NOT NULL REFERENCES clinical.practitioners (id),
    note_type VARCHAR(50) NOT NULL CHECK (note_type IN ('ANAMNESIS', 'CLINICAL_EVOLUTION', 'FOLLOW_UP', 'DISCHARGE_SUMMARY')),
    title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE clinical.exam_orders (
    id UUID PRIMARY KEY,
    patient_id UUID NOT NULL REFERENCES clinical.patients (id),
    encounter_id UUID REFERENCES clinical.encounters (id),
    practitioner_id UUID NOT NULL REFERENCES clinical.practitioners (id),
    exam_code VARCHAR(50),
    code_system VARCHAR(30),
    exam_name VARCHAR(200) NOT NULL,
    status VARCHAR(30) NOT NULL CHECK (status IN ('PENDING', 'SCHEDULED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')),
    requested_at TIMESTAMPTZ NOT NULL,
    scheduled_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    notes TEXT
);

CREATE TABLE clinical.observations (
    id UUID PRIMARY KEY,
    patient_id UUID NOT NULL REFERENCES clinical.patients (id),
    encounter_id UUID REFERENCES clinical.encounters (id),
    exam_order_id UUID REFERENCES clinical.exam_orders (id),
    code VARCHAR(50) NOT NULL,
    code_system VARCHAR(30),
    description TEXT NOT NULL,
    category VARCHAR(50),
    value_type VARCHAR(20) NOT NULL,
    value_raw TEXT NOT NULL,
    value_numeric NUMERIC,
    unit VARCHAR(30),
    observed_at TIMESTAMPTZ NOT NULL
);

COMMIT;
