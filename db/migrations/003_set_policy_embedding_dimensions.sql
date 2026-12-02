DO $$
DECLARE
    current_dimensions INTEGER;
BEGIN
    SELECT attribute.atttypmod
    INTO current_dimensions
    FROM pg_attribute AS attribute
    WHERE attribute.attrelid = TO_REGCLASS('public.policy_chunks')
      AND attribute.attname = 'embedding'
      AND NOT attribute.attisdropped;

    IF current_dimensions IS NULL THEN
        RAISE EXCEPTION
            'policy_chunks.embedding is missing; apply migration 002 first';
    END IF;

    IF current_dimensions = 768 THEN
        RETURN;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM policy_chunks
        WHERE VECTOR_DIMS(embedding) <> 768
    ) THEN
        RAISE EXCEPTION
            'cannot change policy_chunks.embedding to vector(768): existing vectors have another size';
    END IF;

    ALTER TABLE policy_chunks
        ALTER COLUMN embedding TYPE VECTOR(768)
        USING embedding::VECTOR(768);
END;
$$;
