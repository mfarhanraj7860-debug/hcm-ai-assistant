"""Rebuild search chunks for one stored active policy without changing its version."""

import argparse
import asyncio
import sys
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from app.config import get_settings
from app.policies.documents import PolicyUpload, extract_pages, split_pages
from app.policies.embeddings import embed_texts, ensure_embedding_column_size
from app.policies.service import _vector_literal


def main() -> int:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy_id", type=UUID)
    args = parser.parse_args()
    settings = get_settings()

    with psycopg.connect(settings.database_url, row_factory=dict_row) as connection:
        row = connection.execute(
            """
            SELECT p.id, p.name, p.file_id, p.status, f.file_name, f.file_type,
                   f.raw_content
            FROM policies AS p
            JOIN policy_files AS f ON f.id = p.file_id
            WHERE p.id = %s
            """,
            (args.policy_id,),
        ).fetchone()
    if row is None or row["status"] != "active":
        raise SystemExit("Policy must exist and be active")

    upload = PolicyUpload(
        file_name=row["file_name"],
        content_type=row["file_type"],
        content=bytes(row["raw_content"]),
    )
    from app.policies.catalog import policy_code
    chunks = split_pages(
        extract_pages(upload), policy_name=row["name"],
        policy_code=policy_code(row["file_name"], row["name"]),
    )
    if not chunks:
        raise SystemExit("Policy file contains no readable text")
    asyncio.run(ensure_embedding_column_size())
    vectors = asyncio.run(embed_texts(
        [text for _, text in chunks], input_type="document",
    ))

    with psycopg.connect(settings.database_url) as connection:
        current = connection.execute(
            "SELECT file_id, status FROM policies WHERE id = %s FOR UPDATE",
            (args.policy_id,),
        ).fetchone()
        if current != (row["file_id"], "active"):
            raise RuntimeError("Policy changed while its chunks were being rebuilt")
        connection.execute(
            "DELETE FROM policy_chunks WHERE policy_id = %s", (args.policy_id,),
        )
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO policy_chunks (
                    policy_id, page_number, chunk_text, embedding
                ) VALUES (%s, %s, %s, %s::vector)
                """,
                [
                    (args.policy_id, page, text, _vector_literal(vector))
                    for (page, text), vector in zip(chunks, vectors, strict=True)
                ],
            )

    print(f"Reindexed {len(chunks)} chunks for policy {args.policy_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
