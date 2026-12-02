CREATE TABLE IF NOT EXISTS audit_records (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    request_id UUID NOT NULL,
    user_id TEXT NOT NULL DEFAULT '',
    company_id TEXT NOT NULL DEFAULT '',
    role TEXT NOT NULL DEFAULT '',
    event_type TEXT NOT NULL,
    action TEXT NOT NULL,
    result TEXT NOT NULL CHECK (result IN ('success', 'denied', 'error')),
    details JSONB NOT NULL DEFAULT '{}'::JSONB,
    CHECK (JSONB_TYPEOF(details) = 'object')
);

CREATE INDEX IF NOT EXISTS audit_records_time_index ON audit_records (time);
CREATE INDEX IF NOT EXISTS audit_records_request_id_index
    ON audit_records (request_id);

CREATE OR REPLACE FUNCTION prevent_audit_record_changes()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'audit records are append-only';
END;
$$;

DROP TRIGGER IF EXISTS audit_records_append_only ON audit_records;
CREATE TRIGGER audit_records_append_only
BEFORE UPDATE OR DELETE ON audit_records
FOR EACH ROW
EXECUTE FUNCTION prevent_audit_record_changes();
