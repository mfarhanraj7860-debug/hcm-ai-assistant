"""Check the live policy flow with harmless made-up policy text."""

import os
import sys
from uuid import uuid4

from dotenv import load_dotenv
import httpx


TEST_POLICY_TEXT = "Employees get 20 days of annual leave per year."
MATCHING_QUESTION = "How many days of annual leave do employees get?"
UNRELATED_QUESTION = "What is the dress code on Fridays?"
AGENT_URL = "http://127.0.0.1:8000"
MOCK_URL = "http://127.0.0.1:8001"

# These values are used only in request headers and are never printed.
MANAGER_A_TOKEN = "credit-manager"
EMPLOYEE_A_TOKEN = "employee"
EMPLOYEE_B_TOKEN = "employee-b"


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def make_pdf(text: str) -> bytes:
    """Create a one-page PDF containing one harmless sentence."""

    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>"
        ),
        f"<< /Length {len(stream)} >>\nstream\n".encode()
        + stream
        + b"\nendstream",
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
    return bytes(pdf)


def response_error(response: httpx.Response) -> str:
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    return str(detail or f"HTTP {response.status_code}")


def find_search_route(client: httpx.Client) -> tuple[str, str] | None:
    response = client.get("/openapi.json")
    response.raise_for_status()
    for path, path_item in response.json().get("paths", {}).items():
        for method, operation in path_item.items():
            if method.lower() not in {"get", "post"}:
                continue
            description = " ".join(
                [
                    path,
                    str(operation.get("operationId", "")),
                    str(operation.get("summary", "")),
                ]
            ).lower()
            if "polic" in description and "search" in description:
                return method.upper(), path
    return None


def search(
    client: httpx.Client,
    route: tuple[str, str],
    token: str,
    question: str,
) -> tuple[httpx.Response, list[dict]]:
    method, path = route
    inputs = {"question": question, "top_k": 5}
    if method == "GET":
        response = client.get(path, params=inputs, headers=auth(token))
    else:
        response = client.post(path, json=inputs, headers=auth(token))
    if response.status_code != 200:
        return response, []
    body = response.json()
    if isinstance(body, list):
        return response, body
    return response, body.get("results", [])


def source_of(result: dict) -> dict:
    source = result.get("source", result)
    return source if isinstance(source, dict) else {}


def report(step: int, passed: bool, message: str) -> None:
    status = "PASS" if passed else "FAIL"
    print(f"{status} {step}: {message}")


def main() -> int:
    load_dotenv()
    agent_url = os.getenv("POLICY_CHECK_AGENT_URL", AGENT_URL)
    mock_url = os.getenv("BACKEND_BASE_URL", MOCK_URL).rstrip("/")
    policy_name = f"Harmless policy flow check {uuid4().hex[:8]}"
    pdf = make_pdf(TEST_POLICY_TEXT)
    report(1, pdf.startswith(b"%PDF"), "created harmless in-memory test PDF")

    upload_ok = False
    active_policy: dict = {}
    search_route: tuple[str, str] | None = None

    try:
        with httpx.Client(base_url=agent_url, timeout=60.0) as client:
            search_route = find_search_route(client)
            upload_response = client.post(
                "/policies/upload",
                data={"name": policy_name},
                files={"file": ("harmless-policy.pdf", pdf, "application/pdf")},
                headers=auth(MANAGER_A_TOKEN),
            )
            if upload_response.status_code != 200:
                report(2, False, f"upload failed: {response_error(upload_response)}")
            else:
                uploaded = upload_response.json()
                activate_response = client.post(
                    f"/policies/{uploaded['id']}/activate",
                    headers=auth(MANAGER_A_TOKEN),
                )
                if activate_response.status_code != 200:
                    report(
                        2,
                        False,
                        f"activation failed: {response_error(activate_response)}",
                    )
                else:
                    active_policy = activate_response.json()
                    upload_ok = active_policy.get("status") == "active"
                    report(2, upload_ok, "uploaded and activated version 1")

            if not upload_ok:
                reason = "not run because upload or activation failed"
                for step in range(3, 7):
                    report(step, False, reason)
                return 1

            if search_route is None:
                reason = "the running app exposes no policy-search HTTP route"
                report(3, False, reason)
                report(4, False, reason)
                company_b_available = False
                try:
                    identity_response = httpx.get(
                        f"{mock_url}/me",
                        headers=auth(EMPLOYEE_B_TOKEN),
                        timeout=10.0,
                    )
                    company_b_available = identity_response.status_code == 200
                except httpx.HTTPError:
                    pass
                b_reason = reason
                if not company_b_available:
                    b_reason += "; mock backend has no company-B employee identity"
                report(5, False, b_reason)
                report(6, False, reason)
                return 1

            match_response, matches = search(
                client,
                search_route,
                EMPLOYEE_A_TOKEN,
                MATCHING_QUESTION,
            )
            source = source_of(matches[0]) if matches else {}
            source_ok = all(
                source.get(field) is not None
                for field in ("policy_name", "version", "page_number")
            )
            step_3_ok = match_response.status_code == 200 and bool(matches) and source_ok
            report(3, step_3_ok, "matching search returned a complete source")

            unrelated_response, unrelated = search(
                client,
                search_route,
                EMPLOYEE_A_TOKEN,
                UNRELATED_QUESTION,
            )
            step_4_ok = unrelated_response.status_code == 200 and unrelated == []
            report(4, step_4_ok, "unrelated search returned no source")

            company_b_response, company_b_matches = search(
                client,
                search_route,
                EMPLOYEE_B_TOKEN,
                MATCHING_QUESTION,
            )
            step_5_ok = company_b_response.status_code == 200 and company_b_matches == []
            step_5_message = (
                "company B could not see company A policy"
                if step_5_ok
                else f"company B check failed: {response_error(company_b_response)}"
            )
            report(5, step_5_ok, step_5_message)

            second_upload = client.post(
                "/policies/upload",
                data={"name": policy_name},
                files={"file": ("harmless-policy-v2.pdf", pdf, "application/pdf")},
                headers=auth(MANAGER_A_TOKEN),
            )
            active_response, active_matches = search(
                client,
                search_route,
                EMPLOYEE_A_TOKEN,
                MATCHING_QUESTION,
            )
            versions = {source_of(item).get("version") for item in active_matches}
            step_6_ok = (
                second_upload.status_code == 200
                and second_upload.json().get("status") == "draft"
                and active_response.status_code == 200
                and versions == {active_policy.get("version")}
            )
            report(6, step_6_ok, "only the active version was searchable")

            return 0 if all((step_3_ok, step_4_ok, step_5_ok, step_6_ok)) else 1
    except httpx.HTTPError as error:
        report(2, False, f"running services could not complete the flow: {error}")
        reason = "not run because a required service was unavailable"
        for step in range(3, 7):
            report(step, False, reason)
        return 1
    except (KeyError, TypeError, ValueError) as error:
        report(2, False, f"the app returned an unexpected response: {error}")
        reason = "not run because an earlier response was invalid"
        for step in range(3, 7):
            report(step, False, reason)
        return 1


if __name__ == "__main__":
    sys.exit(main())
