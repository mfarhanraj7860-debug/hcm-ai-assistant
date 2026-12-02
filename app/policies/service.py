"""Policy upload, activation, retrieval, and search rules."""

from datetime import datetime
from typing import Any, TypedDict
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row

from app.audit import log_event
from app.auth import Action, Identity, can, same_company
from app.config import get_settings
from app.policies.documents import (
    PDF_TYPE,
    SECTION_HEADING,
    PolicyDocumentError,
    PolicyFileTooLarge,
    PolicyFileTypeUnsupported,
    PolicyUpload,
    extract_pages,
    split_pages,
    validate_upload,
)
from app.policies.embeddings import (
    Embedder,
    embed_texts,
    ensure_embedding_column_size,
)
from app.policies.storage import read_policy_file, save_policy_file
from app.policies.query import search_terms


class PolicyError(RuntimeError):
    pass


class PolicyPermissionDenied(PolicyError):
    pass


class PolicyNotFound(PolicyError):
    pass


class PolicyInputError(PolicyError):
    pass


class PolicyFileTooLargeError(PolicyInputError):
    pass


class PolicyFileTypeError(PolicyInputError):
    pass


class PolicyRecord(TypedDict):
    id: str
    name: str
    company_id: str
    version: int
    status: str
    file_id: str
    uploaded_by: str


class PolicySearchResult(TypedDict):
    text: str
    policy_id: str
    policy_name: str
    version: int
    page_number: int
    similarity: float


class PolicyListItem(TypedDict):
    id: str
    name: str
    version: int
    status: str
    uploaded_by: str
    created_at: datetime


class ActivePdfPolicy(TypedDict):
    policy_id: str
    policy_name: str
    version: int
    file_name: str
    section_count: int


async def upload_policy(
    user: Identity,
    company_id: str,
    name: str,
    file: PolicyUpload,
    *,
    embedder: Embedder | None = None,
    request_id: UUID | None = None,
) -> PolicyRecord:
    """Extract, embed, and save one draft policy version."""

    if not can(user, Action.MANAGE_POLICIES):
        raise PolicyPermissionDenied("You cannot upload policies")
    clean_company_id = company_id.strip()
    if not clean_company_id or not name.strip():
        raise PolicyInputError("Company ID and policy name are required")
    if not same_company(user, clean_company_id):
        raise PolicyPermissionDenied("Policies can be uploaded only for your company")

    settings = get_settings()
    try:
        validate_upload(file, settings.policy_max_file_bytes)
        chunks = split_pages(extract_pages(file))
    except PolicyFileTooLarge as error:
        raise PolicyFileTooLargeError(str(error)) from error
    except PolicyFileTypeUnsupported as error:
        raise PolicyFileTypeError(str(error)) from error
    except PolicyDocumentError as error:
        raise PolicyInputError(str(error)) from error
    if not chunks:
        raise PolicyInputError("Policy file contains no readable text")

    await ensure_embedding_column_size()
    vectors = await embed_texts(
        [text for _, text in chunks],
        input_type="document",
        embedder=embedder,
    )
    policy_id = uuid4()
    clean_name = name.strip()

    async with await psycopg.AsyncConnection.connect(
        settings.database_url,
        row_factory=dict_row,
    ) as connection:
        await connection.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s))",
            (f"{clean_company_id}:{clean_name.lower()}",),
        )
        version_record = await connection.execute(
            """
            SELECT COALESCE(MAX(version), 0) + 1 AS version
            FROM policies
            WHERE company_id = %s AND LOWER(name) = LOWER(%s)
            """,
            (clean_company_id, clean_name),
        )
        version = (await version_record.fetchone())["version"]
        file_id = await save_policy_file(
            file.file_name.strip(),
            file.content_type,
            file.content,
            connection=connection,
        )
        record_cursor = await connection.execute(
            """
            INSERT INTO policies (
                id, name, company_id, version, status, file_id, uploaded_by
            )
            VALUES (%s, %s, %s, %s, 'draft', %s, %s)
            RETURNING
                id::text,
                name,
                company_id,
                version,
                status,
                file_id::text,
                uploaded_by
            """,
            (
                policy_id,
                clean_name,
                clean_company_id,
                version,
                file_id,
                user.user_id,
            ),
        )
        policy = await record_cursor.fetchone()
        async with connection.cursor() as cursor:
            await cursor.executemany(
                """
                INSERT INTO policy_chunks (
                    policy_id, page_number, chunk_text, embedding
                )
                VALUES (%s, %s, %s, %s::vector)
                """,
                [
                    (
                        policy_id,
                        page_number,
                        text,
                        _vector_literal(vector),
                    )
                    for (page_number, text), vector in zip(
                        chunks,
                        vectors,
                        strict=True,
                    )
                ],
            )

    await _audit_policy(user, "upload_policy", policy, request_id)
    return policy


async def activate_policy(
    user: Identity,
    policy_id: str,
    *,
    request_id: UUID | None = None,
) -> PolicyRecord:
    """Activate one version and archive its older active version."""

    if not can(user, Action.MANAGE_POLICIES):
        raise PolicyPermissionDenied("You cannot activate policies")

    settings = get_settings()
    async with await psycopg.AsyncConnection.connect(
        settings.database_url,
        row_factory=dict_row,
    ) as connection:
        cursor = await connection.execute(
            """
            SELECT
                id::text,
                name,
                company_id,
                version,
                status,
                file_id::text,
                uploaded_by
            FROM policies
            WHERE id = %s
            FOR UPDATE
            """,
            (policy_id,),
        )
        policy = await cursor.fetchone()
        if policy is None or not same_company(user, policy["company_id"]):
            raise PolicyNotFound("Policy was not found")

        await connection.execute(
            """
            UPDATE policies
            SET status = 'archived'
            WHERE company_id = %s
              AND LOWER(name) = LOWER(%s)
              AND status = 'active'
              AND id <> %s
            """,
            (policy["company_id"], policy["name"], policy_id),
        )
        updated_cursor = await connection.execute(
            """
            UPDATE policies
            SET status = 'active'
            WHERE id = %s
            RETURNING
                id::text,
                name,
                company_id,
                version,
                status,
                file_id::text,
                uploaded_by
            """,
            (policy_id,),
        )
        policy = await updated_cursor.fetchone()

    await _audit_policy(user, "activate_policy", policy, request_id)
    return policy


async def search_policies(
    user: Identity,
    question: str,
    top_k: int,
    *,
    embedder: Embedder | None = None,
) -> list[PolicySearchResult]:
    """Search active policies only within the verified user's company."""

    if not can(user, Action.SEARCH_POLICIES):
        raise PolicyPermissionDenied("You cannot search policies")
    if not question.strip():
        raise PolicyInputError("Question is required")
    if type(top_k) is not int or top_k <= 0 or top_k > 50:
        raise PolicyInputError("top_k must be a whole number from 1 to 50")

    await ensure_embedding_column_size()
    query_vector = (
        await embed_texts(
            [question],
            input_type="question",
            embedder=embedder,
        )
    )[0]
    vector = _vector_literal(query_vector)
    lexical_query = search_terms(question)
    settings = get_settings()
    async with await psycopg.AsyncConnection.connect(
        settings.database_url,
        row_factory=dict_row,
    ) as connection:
        cursor = await connection.execute(
            """
            SELECT
                pc.chunk_text AS text,
                p.id::text AS policy_id,
                p.name AS policy_name,
                p.version,
                pc.page_number,
                1 - (pc.embedding <=> %s::vector) AS similarity
            FROM policy_chunks AS pc
            JOIN policies AS p ON p.id = pc.policy_id
            WHERE p.company_id = %s
              AND p.status = 'active'
              AND (
                  1 - (pc.embedding <=> %s::vector) >= %s
                  OR POSITION(LOWER(p.name) IN LOWER(%s)) > 0
                  OR to_tsvector('english', pc.chunk_text)
                     @@ plainto_tsquery('english', %s)
              )
            ORDER BY
                (POSITION(LOWER(p.name) IN LOWER(%s)) > 0) DESC,
                CASE WHEN POSITION(LOWER(p.name) IN LOWER(%s)) > 0
                     THEN LENGTH(p.name) ELSE 0 END DESC,
                (to_tsvector('english', pc.chunk_text)
                 @@ plainto_tsquery('english', %s)) DESC,
                ts_rank_cd(
                    to_tsvector('english', pc.chunk_text),
                    plainto_tsquery('english', %s)
                ) DESC,
                pc.embedding <=> %s::vector
            LIMIT %s
            """,
            (
                vector,
                user.company_id,
                vector,
                settings.policy_similarity_cutoff,
                question,
                lexical_query,
                question,
                question,
                lexical_query,
                lexical_query,
                vector,
                top_k,
            ),
        )
        records = await cursor.fetchall()
    return records


async def get_policy_document(
    user: Identity,
    policy_id: str,
) -> dict[str, Any]:
    """Return an original policy file from the user's own company."""

    if not can(user, Action.READ_POLICY_DOCUMENT):
        raise PolicyPermissionDenied("You cannot read policy documents")

    settings = get_settings()
    async with await psycopg.AsyncConnection.connect(
        settings.database_url,
        row_factory=dict_row,
    ) as connection:
        cursor = await connection.execute(
            """
            SELECT
                id::text,
                name,
                company_id,
                version,
                status,
                file_id::text
            FROM policies
            WHERE id = %s AND company_id = %s
            """,
            (policy_id, user.company_id),
        )
        policy = await cursor.fetchone()
        if policy is None:
            raise PolicyNotFound("Policy was not found")
        stored_file = await read_policy_file(
            policy["file_id"],
            connection=connection,
        )
        if stored_file is None:
            raise PolicyNotFound("Policy file was not found")
    return {**policy, **stored_file}


async def list_policies(user: Identity) -> list[PolicyListItem]:
    """List policy versions from the verified user's own company."""

    if not can(user, Action.READ_POLICY_DOCUMENT):
        raise PolicyPermissionDenied("You cannot list policies")

    settings = get_settings()
    async with await psycopg.AsyncConnection.connect(
        settings.database_url,
        row_factory=dict_row,
    ) as connection:
        cursor = await connection.execute(
            """
            SELECT
                id::text,
                name,
                version,
                status,
                uploaded_by,
                created_at
            FROM policies
            WHERE company_id = %s
            ORDER BY name, version DESC
            """,
            (user.company_id,),
        )
        return await cursor.fetchall()


async def active_pdf_policies(user: Identity) -> list[ActivePdfPolicy]:
    """List up to two active PDF policies to resolve a singular PDF question."""

    if not can(user, Action.SEARCH_POLICIES):
        raise PolicyPermissionDenied("You cannot search policies")
    settings = get_settings()
    async with await psycopg.AsyncConnection.connect(
        settings.database_url,
        row_factory=dict_row,
    ) as connection:
        cursor = await connection.execute(
            """
            SELECT p.id::text AS policy_id, p.name AS policy_name,
                   p.version, f.file_name, f.raw_content
            FROM policies AS p
            JOIN policy_files AS f ON f.id = p.file_id
            WHERE p.company_id = %s AND p.status = 'active'
              AND f.file_type = %s
            ORDER BY p.name
            LIMIT 2
            """,
            (user.company_id, PDF_TYPE),
        )
        rows = await cursor.fetchall()
    return [
        {
            "policy_id": row["policy_id"],
            "policy_name": row["policy_name"],
            "version": row["version"],
            "file_name": row["file_name"],
            "section_count": sum(
                len(SECTION_HEADING.findall(text))
                for _, text in extract_pages(PolicyUpload(
                    file_name=row["file_name"],
                    content_type=PDF_TYPE,
                    content=bytes(row["raw_content"]),
                ))
            ),
        }
        for row in rows
    ]


def _vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(str(value) for value in vector) + "]"


async def _audit_policy(
    user: Identity,
    action: str,
    policy: PolicyRecord,
    request_id: UUID | None,
) -> None:
    await log_event(
        request_id=request_id or uuid4(),
        user_id=user.user_id,
        company_id=policy["company_id"],
        role=user.role.value,
        event_type="policy_change",
        action=action,
        result="success",
        details={
            "policy_id": policy["id"],
            "name": policy["name"],
            "version": policy["version"],
        },
    )
