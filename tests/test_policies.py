"""Integration tests for policy storage and company-safe search."""

import asyncio
from io import BytesIO
import math
from pathlib import Path
from uuid import uuid4

from docx import Document
import psycopg
from psycopg.rows import dict_row
import pytest

from app.auth import Identity, Role
from app.config import get_settings
from app.policies import (
    PolicyInputError,
    PolicyNotFound,
    PolicyPermissionDenied,
    PolicyUpload,
    activate_policy,
    active_policy_catalog,
    active_pdf_policies,
    get_policy_document,
    search_policies,
    upload_policy,
)


MANAGER_A = Identity(
    user_id="manager-a",
    company_id="company-a",
    role=Role.CREDIT_MANAGER,
)
MANAGER_B = Identity(
    user_id="manager-b",
    company_id="company-b",
    role=Role.CREDIT_MANAGER,
)
EMPLOYEE_A = Identity(
    user_id="employee-a1",
    company_id="company-a",
    role=Role.EMPLOYEE,
)


@pytest.fixture(autouse=True)
def clean_policy_tables() -> None:
    with psycopg.connect(get_settings().database_url, autocommit=True) as connection:
        connection.execute(
            """
            TRUNCATE policy_chunks, policies, policy_files
            RESTART IDENTITY CASCADE
            """
        )


def fake_embedder(texts: list[str]) -> list[list[float]]:
    vectors: list[list[float]] = []
    for text in texts:
        normalized = text.lower()
        if "leave" in normalized or "vacation" in normalized or "annual" in normalized:
            category = 0
        elif "security" in normalized or "password" in normalized:
            category = 1
        else:
            category = 2
        vector = [0.0] * get_settings().gemini_embedding_dimensions
        vector[category] = 1.0
        vectors.append(vector)
    return vectors


def word_upload(text: str, file_name: str = "policy.docx") -> PolicyUpload:
    document = Document()
    document.add_paragraph(text)
    output = BytesIO()
    document.save(output)
    return PolicyUpload(
        file_name=file_name,
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),
        content=output.getvalue(),
    )


def pdf_upload(text: str, file_name: str = "policy.pdf") -> PolicyUpload:
    escaped_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    content_stream = f"BT /F1 12 Tf 72 720 Td ({escaped_text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>"
        ),
        (
            f"<< /Length {len(content_stream)} >>\nstream\n".encode()
            + content_stream
            + b"\nendstream"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, item in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode())
        pdf.extend(item)
        pdf.extend(b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode()
    )
    return PolicyUpload(
        file_name=file_name,
        content_type="application/pdf",
        content=bytes(pdf),
    )


def run(coroutine):
    return asyncio.run(coroutine)


def fetch_all(query: str, parameters: tuple = ()) -> list[dict]:
    with psycopg.connect(
        get_settings().database_url,
        row_factory=dict_row,
    ) as connection:
        return connection.execute(query, parameters).fetchall()


def upload(
    user: Identity,
    company_id: str,
    name: str,
    text: str,
    *,
    request_id=None,
):
    return run(
        upload_policy(
            user,
            company_id,
            name,
            word_upload(text),
            embedder=fake_embedder,
            request_id=request_id,
        )
    )


def test_upload_splits_and_saves_file_and_chunks() -> None:
    original = word_upload(" ".join(["leave"] * 1_050))

    policy = run(
        upload_policy(
            MANAGER_A,
            "company-a",
            "Leave policy",
            original,
            embedder=fake_embedder,
        )
    )

    chunks = fetch_all(
        """
        SELECT page_number, chunk_text
        FROM policy_chunks
        WHERE policy_id = %s
        ORDER BY id
        """,
        (policy["id"],),
    )
    document = run(get_policy_document(MANAGER_A, policy["id"]))

    assert policy["status"] == "draft"
    assert policy["version"] == 1
    assert len(chunks) == 4
    assert all(chunk["page_number"] == 1 for chunk in chunks)
    assert document["content"] == original.content
    assert document["file_name"] == "policy.docx"


def test_policy_chunks_keep_document_line_breaks() -> None:
    from app.policies.documents import split_pages

    page = "Annual leave 20 paid working days\nSick leave 10 paid working days"
    assert split_pages([(1, page)]) == [(1, page)]


def test_policy_chunks_separate_numbered_sections() -> None:
    from app.policies.documents import split_pages

    page = (
        "Policy header\n1. Purpose and scope\nEmployees can request leave.\n"
        "2. Annual leave entitlements\nAnnual leave 20 paid working days."
    )

    assert split_pages([(1, page)]) == [
        (1, "Policy header\n1. Purpose and scope\nEmployees can request leave."),
        (1, "2. Annual leave entitlements\nAnnual leave 20 paid working days."),
    ]


def test_faq_chunks_keep_header_policy_id_despite_cross_reference() -> None:
    from app.policies.documents import split_pages

    page = (
        "HR-POL-01: Employment\n7. Frequently Asked Questions\n"
        "Q: How long is probation? 3 months.\n"
        "Q: Can I take leave? See HR-POL-04."
    )
    chunks = split_pages([(1, page)], policy_name="Employment")
    faq = [text for _, text in chunks if "Q:" in text]
    assert len(faq) == 2
    assert all(text.startswith("HR-POL-01 |") for text in faq)


def test_pdf_upload_extracts_searchable_text() -> None:
    policy = run(
        upload_policy(
            MANAGER_A,
            "company-a",
            "PDF leave policy",
            pdf_upload("leave vacation"),
            embedder=fake_embedder,
        )
    )
    run(activate_policy(MANAGER_A, policy["id"]))

    results = run(
        search_policies(
            EMPLOYEE_A,
            "vacation",
            1,
            embedder=fake_embedder,
        )
    )

    assert results[0]["text"].endswith("leave vacation")
    assert results[0]["page_number"] == 1


def test_combined_pdf_catalog_discovers_ten_indexed_policy_sections() -> None:
    codes = " ".join(f"HR-POL-{number:02d}" for number in range(1, 11))
    policy = run(upload_policy(
        MANAGER_A, "company-a", "Combined HR manual",
        pdf_upload(codes, "combined.pdf"), embedder=fake_embedder,
    ))
    run(activate_policy(MANAGER_A, policy["id"]))

    catalog = run(active_policy_catalog(EMPLOYEE_A))
    assert [item["policy_code"] for item in catalog] == [
        f"HR-POL-{number:02d}" for number in range(1, 11)
    ]


def test_probation_retrieval_keeps_canonical_policy_id() -> None:
    policy = run(upload_policy(
        MANAGER_A, "company-a", "Employment",
        pdf_upload("HR-POL-01 Employment and probation. 3. Probation Period: 3 months.", "HR-POL-01.pdf"),
        embedder=fake_embedder,
    ))
    run(activate_policy(MANAGER_A, policy["id"]))

    matches = run(search_policies(
        EMPLOYEE_A, "What is the probation period?", 5, embedder=fake_embedder,
    ))
    assert matches[0]["policy_code"] == "HR-POL-01"
    assert "3 months" in matches[0]["text"]


def test_pdf_overview_uses_only_active_company_files() -> None:
    own = run(upload_policy(
        MANAGER_A, "company-a", "Leave policy",
        pdf_upload("Annual leave 20 paid working days", "leave.pdf"),
        embedder=fake_embedder,
    ))
    run(activate_policy(MANAGER_A, own["id"]))
    run(upload_policy(
        MANAGER_A, "company-a", "Draft PDF",
        pdf_upload("Draft rules", "draft.pdf"),
        embedder=fake_embedder,
    ))
    other = run(upload_policy(
        MANAGER_B, "company-b", "Private PDF",
        pdf_upload("Private rules", "private.pdf"),
        embedder=fake_embedder,
    ))
    run(activate_policy(MANAGER_B, other["id"]))

    pdfs = run(active_pdf_policies(EMPLOYEE_A))

    assert len(pdfs) == 1
    assert pdfs[0]["policy_id"] == own["id"]
    assert pdfs[0]["file_name"] == "leave.pdf"


def test_draft_and_archived_versions_are_not_searchable() -> None:
    first = upload(MANAGER_A, "company-a", "Leave policy", "leave vacation")

    draft_results = run(
        search_policies(
            EMPLOYEE_A,
            "vacation",
            5,
            embedder=fake_embedder,
        )
    )
    run(activate_policy(MANAGER_A, first["id"]))
    second = upload(MANAGER_A, "company-a", "Leave policy", "leave new rules")
    run(activate_policy(MANAGER_A, second["id"]))
    active_results = run(
        search_policies(
            EMPLOYEE_A,
            "vacation",
            5,
            embedder=fake_embedder,
        )
    )

    assert draft_results == []
    assert {result["policy_id"] for result in active_results} == {second["id"]}


def test_activating_new_version_archives_old_active_version() -> None:
    first = upload(MANAGER_A, "company-a", "Security", "security password")
    run(activate_policy(MANAGER_A, first["id"]))
    second = upload(MANAGER_A, "company-a", "Security", "security updates")

    activated = run(activate_policy(MANAGER_A, second["id"]))
    records = fetch_all(
        """
        SELECT id::text, version, status
        FROM policies
        WHERE company_id = 'company-a' AND name = 'Security'
        ORDER BY version
        """
    )

    assert activated["version"] == 2
    assert records == [
        {"id": first["id"], "version": 1, "status": "archived"},
        {"id": second["id"], "version": 2, "status": "active"},
    ]


def test_company_a_cannot_search_or_read_company_b_policy() -> None:
    policy_b = upload(MANAGER_B, "company-b", "Leave B", "leave vacation")
    run(activate_policy(MANAGER_B, policy_b["id"]))

    results = run(
        search_policies(
            EMPLOYEE_A,
            "vacation",
            5,
            embedder=fake_embedder,
        )
    )

    assert results == []
    with pytest.raises(PolicyNotFound):
        run(get_policy_document(EMPLOYEE_A, policy_b["id"]))
    assert run(get_policy_document(MANAGER_B, policy_b["id"]))["company_id"] == (
        "company-b"
    )


def test_employee_cannot_upload_policy() -> None:
    with pytest.raises(PolicyPermissionDenied):
        upload(EMPLOYEE_A, "company-a", "Leave", "leave vacation")


@pytest.mark.parametrize(
    "bad_file",
    [
        PolicyUpload(
            file_name="empty.pdf",
            content_type="application/pdf",
            content=b"",
        ),
        PolicyUpload(
            file_name="policy.txt",
            content_type="text/plain",
            content=b"not a policy document",
        ),
        PolicyUpload(
            file_name="policy.pdf",
            content_type="text/plain",
            content=b"wrong declared type",
        ),
    ],
)
def test_empty_and_wrong_file_types_are_rejected(bad_file: PolicyUpload) -> None:
    with pytest.raises(PolicyInputError):
        run(
            upload_policy(
                MANAGER_A,
                "company-a",
                "Bad policy",
                bad_file,
                embedder=fake_embedder,
            )
        )

    assert fetch_all("SELECT id FROM policy_files") == []


def test_file_over_configured_size_limit_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "policy_max_file_bytes", 10)

    with pytest.raises(PolicyInputError, match="allowed limit"):
        run(
            upload_policy(
                MANAGER_A,
                "company-a",
                "Large policy",
                word_upload("leave vacation"),
                embedder=fake_embedder,
            )
        )

    assert fetch_all("SELECT id FROM policy_files") == []


def test_question_with_no_close_match_returns_empty() -> None:
    policy = upload(MANAGER_A, "company-a", "Leave", "leave vacation")
    run(activate_policy(MANAGER_A, policy["id"]))

    results = run(
        search_policies(
            EMPLOYEE_A,
            "astronomy observatory",
            5,
            embedder=fake_embedder,
        )
    )

    assert results == []


def test_semantic_paraphrase_matches_without_admitting_unrelated_question() -> None:
    def calibrated_embedder(texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            similarity = (
                0.68 if text.startswith("annual")
                else 0.65 if text.startswith("bring")
                else 1.0
            )
            vectors.append(
                [similarity, math.sqrt(1 - similarity**2)]
                + [0.0] * (get_settings().gemini_embedding_dimensions - 2)
            )
        return vectors

    policy = run(upload_policy(
        MANAGER_A, "company-a", "Benefits",
        word_upload("Annual leave 20 paid working days."),
        embedder=calibrated_embedder,
    ))
    run(activate_policy(MANAGER_A, policy["id"]))

    matches = run(search_policies(
        EMPLOYEE_A, "How much vacation time do I get?", 3,
        embedder=calibrated_embedder,
    ))
    unrelated = run(search_policies(
        EMPLOYEE_A, "Can I bring my dog to work?", 3,
        embedder=calibrated_embedder,
    ))

    assert len(matches) == 1
    assert matches[0]["policy_id"] == policy["id"]
    assert unrelated == []


def test_search_results_include_source_fields() -> None:
    policy = upload(MANAGER_A, "company-a", "Leave handbook", "leave vacation")
    run(activate_policy(MANAGER_A, policy["id"]))

    results = run(
        search_policies(
            EMPLOYEE_A,
            "vacation",
            1,
            embedder=fake_embedder,
        )
    )

    assert len(results) == 1
    assert results[0]["policy_name"] == "Leave handbook"
    assert results[0]["version"] == 1
    assert results[0]["page_number"] == 1
    assert results[0]["text"].endswith("leave vacation")


def test_question_naming_policy_finds_it_below_similarity_cutoff() -> None:
    policy = upload(
        MANAGER_A, "company-a", "Sick leave",
        "Employees receive seven paid sick days.",
    )
    run(activate_policy(MANAGER_A, policy["id"]))

    results = run(
        search_policies(
            EMPLOYEE_A, "Give me Sick leave policy.", 3,
            embedder=fake_embedder,
        )
    )

    assert len(results) == 1
    assert results[0]["policy_id"] == policy["id"]
    assert results[0]["text"].endswith("Employees receive seven paid sick days.")


def test_question_finds_sick_leave_inside_broader_policy() -> None:
    def mismatched_embedder(texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vector = [0.0] * get_settings().gemini_embedding_dimensions
            vector[0 if text.startswith("Give me") else 1] = 1.0
            vectors.append(vector)
        return vectors

    policy = run(upload_policy(
        MANAGER_A, "company-a", "Employee Leave Policy (Demo)",
        word_upload("Sick leave 10 paid working days."),
        embedder=mismatched_embedder,
    ))
    run(activate_policy(MANAGER_A, policy["id"]))

    results = run(search_policies(
        EMPLOYEE_A, "Give me Sick leave policy.", 3,
        embedder=mismatched_embedder,
    ))

    assert len(results) == 1
    assert results[0]["policy_id"] == policy["id"]
    assert results[0]["text"].endswith("Sick leave 10 paid working days.")


def test_roman_urdu_question_finds_annual_leave() -> None:
    def mismatched_embedder(texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vector = [0.0] * get_settings().gemini_embedding_dimensions
            vector[0 if text.startswith("annual policy") else 1] = 1.0
            vectors.append(vector)
        return vectors

    policy = run(upload_policy(
        MANAGER_A, "company-a", "Employee Leave Policy (Demo)",
        word_upload("Annual leave 20 paid working days."),
        embedder=mismatched_embedder,
    ))
    run(activate_policy(MANAGER_A, policy["id"]))

    results = run(search_policies(
        EMPLOYEE_A, "annual policy ke barey me btaao.", 3,
        embedder=mismatched_embedder,
    ))

    assert len(results) == 1
    assert results[0]["policy_id"] == policy["id"]
    assert results[0]["text"].endswith("Annual leave 20 paid working days.")


def test_policy_audit_details_do_not_contain_file_text() -> None:
    request_id = uuid4()
    secret_text = "leave private-policy-file-text"

    policy = upload(
        MANAGER_A,
        "company-a",
        "Audited policy",
        secret_text,
        request_id=request_id,
    )
    audit_records = fetch_all(
        "SELECT details FROM audit_records WHERE request_id = %s",
        (request_id,),
    )

    assert audit_records == [
        {
            "details": {
                "policy_id": policy["id"],
                "name": "Audited policy",
                "version": 1,
            }
        }
    ]
    assert secret_text not in str(audit_records)
