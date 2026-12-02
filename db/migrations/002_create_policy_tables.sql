CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS policy_files (
    id UUID PRIMARY KEY,
    file_name TEXT NOT NULL CHECK (BTRIM(file_name) <> ''),
    file_size BIGINT NOT NULL CHECK (file_size > 0),
    file_type TEXT NOT NULL CHECK (
        file_type IN (
            'application/pdf',
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )
    ),
    raw_content BYTEA NOT NULL CHECK (OCTET_LENGTH(raw_content) = file_size),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS policies (
    id UUID PRIMARY KEY,
    name TEXT NOT NULL CHECK (BTRIM(name) <> ''),
    company_id TEXT NOT NULL CHECK (BTRIM(company_id) <> ''),
    version INTEGER NOT NULL CHECK (version > 0),
    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'active', 'archived')),
    file_id UUID NOT NULL UNIQUE REFERENCES policy_files(id),
    uploaded_by TEXT NOT NULL CHECK (BTRIM(uploaded_by) <> ''),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (company_id, name, version)
);

CREATE UNIQUE INDEX IF NOT EXISTS policies_one_active_version
    ON policies (company_id, LOWER(name))
    WHERE status = 'active';

CREATE INDEX IF NOT EXISTS policies_company_status_index
    ON policies (company_id, status);

CREATE TABLE IF NOT EXISTS policy_chunks (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    policy_id UUID NOT NULL REFERENCES policies(id) ON DELETE CASCADE,
    page_number INTEGER NOT NULL CHECK (page_number > 0),
    chunk_text TEXT NOT NULL CHECK (BTRIM(chunk_text) <> ''),
    embedding VECTOR(768) NOT NULL
);

CREATE INDEX IF NOT EXISTS policy_chunks_policy_id_index
    ON policy_chunks (policy_id);
