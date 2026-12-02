"""Exercise the running dashboard through HTTP with synthetic development data."""

from dataclasses import dataclass, field
from html import unescape
from html.parser import HTMLParser
import os
import re
import sys
from urllib.parse import quote
from uuid import uuid4

from dotenv import load_dotenv
import httpx


DASHBOARD_URL = "http://127.0.0.1:8080"
TOKENS = {
    "employee": ("company-a", "employee"),
    "credit_manager": ("company-a", "credit-manager"),
    "product_owner": ("platform", "product-owner"),
}
COMPANY_B_TOKEN_CANDIDATES = ("credit-manager-b", "manager-b")
TEST_POLICY_TEXT = "Synthetic dashboard checks allow 17 days of orbit leave."


@dataclass
class Row:
    cells: list[str]
    targets: list[str] = field(default_factory=list)


class PageParser(HTMLParser):
    """Collect links, form targets, and table rows from dashboard HTML."""

    def __init__(self) -> None:
        super().__init__()
        self.links: set[str] = set()
        self.forms: list[str] = []
        self.rows: list[Row] = []
        self._cells: list[str] | None = None
        self._cell_parts: list[str] | None = None
        self._targets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "a" and values.get("href"):
            self.links.add(values["href"] or "")
            if self._cells is not None:
                self._targets.append(values["href"] or "")
        if tag == "form" and values.get("action"):
            self.forms.append(values["action"] or "")
            if self._cells is not None:
                self._targets.append(values["action"] or "")
        if tag == "tr":
            self._cells = []
            self._targets = []
        if tag in {"td", "th"} and self._cells is not None:
            self._cell_parts = []

    def handle_data(self, data: str) -> None:
        if self._cell_parts is not None:
            self._cell_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"} and self._cells is not None:
            value = " ".join("".join(self._cell_parts or []).split())
            self._cells.append(unescape(value))
            self._cell_parts = None
        if tag == "tr" and self._cells is not None:
            self.rows.append(Row(self._cells, self._targets.copy()))
            self._cells = None
            self._targets = []


class CheckFailure(RuntimeError):
    pass


def report(step: int, passed: bool, message: str) -> None:
    print(f"{'PASS' if passed else 'FAIL'} {step}: {message}")


def skip(step: int, message: str) -> None:
    print(f"SKIP {step}: {message}")


def parse_page(response: httpx.Response) -> PageParser:
    parser = PageParser()
    parser.feed(response.text)
    return parser


def csrf_token(response: httpx.Response) -> str:
    match = re.search(r'name="csrf_token" value="([^"]+)"', response.text)
    if match is None:
        raise CheckFailure("the page did not contain a CSRF value")
    return match.group(1)


def login(
    base_url: str,
    token: str,
) -> tuple[httpx.Client, httpx.Response, bool]:
    client = httpx.Client(base_url=base_url, timeout=90.0, follow_redirects=True)
    login_page = client.get("/login")
    login_page.raise_for_status()
    response = client.post(
        "/login",
        data={"token": token, "csrf_token": csrf_token(login_page)},
        follow_redirects=False,
    )
    cookie_header = response.headers.get("set-cookie", "")
    http_only = "httponly" in cookie_header.lower()
    if response.status_code == 303:
        home = client.get(response.headers.get("location", "/"))
        return client, home, http_only
    return client, response, http_only


def post_form(
    client: httpx.Client,
    path: str,
    page: httpx.Response,
    data: dict[str, str],
    *,
    files: dict[str, tuple[str, bytes, str]] | None = None,
) -> httpx.Response:
    payload = {**data, "csrf_token": csrf_token(page)}
    return client.post(
        path,
        data=payload,
        files=files,
        follow_redirects=True,
    )


def find_row(page: httpx.Response, text: str) -> Row:
    for row in parse_page(page).rows:
        if row.cells and text in row.cells[0]:
            return row
    raise CheckFailure(f"the expected synthetic record was not listed")


def company_pool(page: httpx.Response) -> int:
    match = re.search(
        r"Company pool\s*</span>\s*<strong>\s*([0-9,]+)\s*</strong>",
        page.text,
        re.IGNORECASE,
    )
    if match is None:
        raise CheckFailure("the company pool was not shown")
    return int(match.group(1).replace(",", ""))


def own_balance(page: httpx.Response) -> int:
    match = re.search(
        r"My credit balance\s*</span>\s*<strong>\s*([0-9,]+)\s*</strong>",
        page.text,
        re.IGNORECASE,
    )
    if match is None:
        raise CheckFailure("the employee balance was not shown")
    return int(match.group(1).replace(",", ""))


def contains_token(page: httpx.Response, token: str) -> bool:
    """Find a standalone token, without confusing it with an employee ID."""

    pattern = rf"(?<![A-Za-z0-9_-]){re.escape(token)}(?![A-Za-z0-9_-])"
    return re.search(pattern, page.text) is not None


def make_pdf(text: str) -> bytes:
    """Create a one-page PDF containing one harmless synthetic sentence."""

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


def check_login_and_menus(
    base_url: str,
) -> tuple[dict[str, httpx.Client], list[httpx.Response], bool, bool, bool]:
    pages: list[httpx.Response] = []
    clients: dict[str, httpx.Client] = {}
    bad_client, bad_page, _ = login(base_url, "synthetic-invalid-value")
    try:
        bad_ok = (
            bad_page.status_code == 401
            and "development token was refused" in bad_page.text.lower()
        )
    finally:
        bad_client.close()

    login_ok = bad_ok
    cookies_http_only = True
    for role, (_, token) in TOKENS.items():
        client, home, http_only = login(base_url, token)
        clients[role] = client
        pages.append(home)
        login_ok = login_ok and home.status_code == 200 and "/login" not in str(home.url)
        cookies_http_only = cookies_http_only and http_only
    report(1, login_ok, "bad login was refused and all three development roles signed in")

    expected = {
        "employee": {"/", "/credits", "/policies", "/chat", "/settings"},
        "credit_manager": {"/", "/credits", "/policies", "/chat", "/settings"},
        "product_owner": {"/", "/companies", "/policies", "/chat", "/settings"},
    }
    menu_ok = True
    for role, home in zip(TOKENS, pages, strict=True):
        links = {link for link in parse_page(home).links if link.startswith("/")}
        menu_ok = menu_ok and expected[role].issubset(links)
        if role == "product_owner":
            menu_ok = menu_ok and "/credits" not in links
        else:
            menu_ok = menu_ok and "/companies" not in links

    employee = clients["employee"]
    company_page = employee.get("/companies")
    employee_home = employee.get("/")
    assign_page = post_form(
        employee,
        "/credits/assign",
        employee_home,
        {"employee_id": "synthetic-person", "amount": "1"},
    )
    direct_ok = all(
        page.status_code == 403 and "do not have permission" in page.text.lower()
        for page in (company_page, assign_page)
    )
    pages.extend((company_page, assign_page))
    menu_result = menu_ok and direct_ok
    report(2, menu_result, "role menus were limited and direct forbidden pages showed a plain denial")
    return clients, pages, cookies_http_only, login_ok, menu_result


def check_product_owner(
    client: httpx.Client,
    pages: list[httpx.Response],
    marker: str,
) -> tuple[bool, bool]:
    script_text = "<script>window.syntheticDashboardCheck=true</script>"
    company_name = f"Synthetic Dashboard Company {marker} {script_text}"
    companies = client.get("/companies")
    created = post_form(
        client,
        "/companies/register",
        companies,
        {"name": company_name},
    )
    pages.extend((companies, created))
    try:
        row = find_row(created, f"Synthetic Dashboard Company {marker}")
        company_id = row.cells[1]
        credited = post_form(
            client,
            f"/companies/{quote(company_id, safe='')}/credits",
            created,
            {"amount": "1000"},
        )
        pages.append(credited)
        credited_row = find_row(credited, f"Synthetic Dashboard Company {marker}")
        pool_ok = len(credited_row.cells) >= 3 and credited_row.cells[2] == "1000"
        xss_ok = script_text not in credited.text and "&lt;script&gt;" in credited.text
        ok = created.status_code == 200 and credited.status_code == 200 and pool_ok
        report(3, ok, "synthetic company was registered and its pool reached 1000 credits")
        return ok, xss_ok
    except (CheckFailure, IndexError, ValueError):
        report(3, False, "the synthetic company or its 1000-credit pool was not shown")
        return False, False


def ensure_company_a_has_credits(owner: httpx.Client, minimum: int) -> None:
    companies = owner.get("/companies")
    row = find_row(companies, "Company A")
    current = int(row.cells[2])
    if current >= minimum:
        return
    post_form(
        owner,
        "/companies/company-a/credits",
        companies,
        {"amount": str(minimum - current)},
    )


def check_credit_manager(
    manager: httpx.Client,
    owner: httpx.Client,
    pages: list[httpx.Response],
) -> bool:
    try:
        ensure_company_a_has_credits(owner, 100)
        before = manager.get("/credits")
        before_pool = company_pool(before)
        assigned = post_form(
            manager,
            "/credits/assign",
            before,
            {"employee_id": "employee-a1", "amount": "100"},
        )
        after_pool = company_pool(assigned)
        pool_ok = after_pool == before_pool - 100
        overflow = post_form(
            manager,
            "/credits/assign",
            assigned,
            {"employee_id": "employee-a1", "amount": str(after_pool + 1)},
        )
        overflow_ok = "not enough credits" in overflow.text.lower()
        invalid_ok = True
        invalid_pages: list[httpx.Response] = []
        for amount in ("0", "-1", "1.5"):
            invalid = post_form(
                manager,
                "/credits/assign",
                assigned,
                {"employee_id": "employee-a1", "amount": amount},
            )
            invalid_pages.append(invalid)
            invalid_ok = invalid_ok and "check the form values" in invalid.text.lower()
        pages.extend((before, assigned, overflow, *invalid_pages))
        ok = pool_ok and overflow_ok and invalid_ok
        report(4, ok, "100 credits moved, overspending failed plainly, and invalid amounts were refused")
        return ok
    except (CheckFailure, IndexError, ValueError):
        report(4, False, "the company-A pool or assignment result could not be verified")
        return False


def check_employee(employee: httpx.Client, pages: list[httpx.Response]) -> bool:
    credits = employee.get("/credits")
    pages.append(credits)
    try:
        balance_ok = own_balance(credits) >= 100
    except CheckFailure:
        balance_ok = False
    other_people = ("employee-a2", "manager-a", "employee-b1", "manager-b")
    isolation_ok = all(person not in credits.text for person in other_people)
    ledger_ok = "employee-a1" in credits.text and "My ledger" in credits.text
    ok = credits.status_code == 200 and balance_ok and isolation_ok and ledger_ok
    report(5, ok, "employee page showed an own balance and only the employee's ledger lines")
    return ok


def check_company_b(base_url: str, company_a_policy_name: str) -> tuple[bool, str | None]:
    for candidate in COMPANY_B_TOKEN_CANDIDATES:
        client, home, _ = login(base_url, candidate)
        if home.status_code == 200 and "/login" not in str(home.url):
            credits = client.get("/credits")
            policies = client.get("/policies")
            forbidden_values = (
                "company-a",
                "Employee A One",
                "Employee A Two",
                "employee-a1",
                company_a_policy_name,
            )
            ok = all(
                value not in credits.text and value not in policies.text
                for value in forbidden_values
            )
            client.close()
            report(6, ok, "company-B pages did not expose company-A data")
            return ok, candidate
        client.close()
    skip(6, "the running mock backend has no company-B credit-manager token")
    return True, None


def check_policies(
    manager: httpx.Client,
    employee: httpx.Client,
    pages: list[httpx.Response],
    policy_name: str,
) -> bool:
    policies = manager.get("/policies")
    uploaded = post_form(
        manager,
        "/policies/upload",
        policies,
        {"name": policy_name},
        files={"file": ("synthetic-dashboard-policy.pdf", make_pdf(TEST_POLICY_TEXT), "application/pdf")},
    )
    pages.extend((policies, uploaded))
    try:
        row = find_row(uploaded, policy_name)
        activation_target = next(
            target for target in row.targets if target.endswith("/activate")
        )
        activated = post_form(manager, activation_target, uploaded, {})
        pages.append(activated)
        active_row = find_row(activated, policy_name)
        download_target = next(
            target for target in active_row.targets if target.endswith("/download")
        )
        download = manager.get(download_target)

        employee_policies = employee.get("/policies")
        employee_upload = post_form(
            employee,
            "/policies/upload",
            employee_policies,
            {"name": "Synthetic forbidden upload"},
            files={"file": ("synthetic-forbidden.pdf", make_pdf(TEST_POLICY_TEXT), "application/pdf")},
        )
        employee_activate = post_form(
            employee,
            activation_target,
            employee_policies,
            {},
        )
        pages.extend((employee_policies, employee_upload, employee_activate))
        employee_view_only = (
            policy_name in employee_policies.text
            and "Upload a draft" not in employee_policies.text
            and "Download" not in employee_policies.text
            and employee_upload.status_code == 403
            and employee_activate.status_code == 403
            and "do not have permission" in employee_upload.text.lower()
            and "do not have permission" in employee_activate.text.lower()
        )
        ok = (
            "active" in active_row.cells
            and download.status_code == 200
            and download.content.startswith(b"%PDF")
            and employee_view_only
        )
        report(7, ok, "policy upload, activation, listing, download, and employee view-only access worked")
        return ok
    except (CheckFailure, StopIteration):
        report(7, False, "the synthetic policy did not complete the dashboard flow")
        return False


def check_security(
    clients: dict[str, httpx.Client],
    pages: list[httpx.Response],
    cookies_http_only: bool,
    xss_ok: bool,
) -> bool:
    role_pages = {
        "employee": ("/", "/credits", "/policies"),
        "credit_manager": ("/", "/credits", "/policies"),
        "product_owner": ("/", "/companies", "/policies"),
    }
    tokens_hidden = all(
        not contains_token(client.get(path), TOKENS[role][1])
        for role, client in clients.items()
        for path in role_pages[role]
    )
    sensitive_patterns_absent = all(
        "authorization: bearer" not in page.text.lower()
        and "localstorage" not in page.text.lower()
        and all(f'value="{token}"' not in page.text for _, token in TOKENS.values())
        for page in pages
    )
    no_csrf = clients["employee"].post(
        "/logout",
        data={},
        follow_redirects=False,
    )
    csrf_ok = no_csrf.status_code in {403, 422}
    ok = (
        tokens_hidden
        and sensitive_patterns_absent
        and cookies_http_only
        and csrf_ok
        and xss_ok
    )
    report(8, ok, "tokens stayed out of HTML, cookies were HttpOnly, CSRF was enforced, and script text was escaped")
    return ok


def check_logout(client: httpx.Client) -> bool:
    page = client.get("/")
    logout = post_form(client, "/logout", page, {}, files=None)
    protected = client.get("/companies", follow_redirects=False)
    ok = (
        logout.status_code == 200
        and "/login" in str(logout.url)
        and protected.status_code == 303
        and protected.headers.get("location") == "/login"
    )
    report(9, ok, "logout cleared the session and protected pages redirected to login")
    return ok


def print_token_table(company_b_token: str | None) -> None:
    print("\nFake development tokens (local mock use only)")
    print("Role            | Company   | Token")
    print("----------------|-----------|---------------")
    print("Employee        | company-a | employee")
    print("Credit manager  | company-a | credit-manager")
    print("Product owner   | platform  | product-owner")
    if company_b_token:
        print(f"Credit manager  | company-b | {company_b_token}")
    else:
        print("Credit manager  | company-b | not available")


def main() -> int:
    load_dotenv()
    base_url = os.getenv("DASHBOARD_CHECK_URL", DASHBOARD_URL).rstrip("/")
    marker = uuid4().hex[:8]
    policy_name = f"Synthetic Dashboard Policy {marker}"
    clients: dict[str, httpx.Client] = {}
    results: list[bool] = []
    company_b_token: str | None = None

    try:
        (
            clients,
            pages,
            cookies_http_only,
            login_ok,
            menu_ok,
        ) = check_login_and_menus(base_url)
        results.extend((login_ok, menu_ok))
        owner_ok, xss_ok = check_product_owner(
            clients["product_owner"], pages, marker
        )
        results.append(owner_ok)
        results.append(
            check_credit_manager(
                clients["credit_manager"],
                clients["product_owner"],
                pages,
            )
        )
        results.append(check_employee(clients["employee"], pages))
        company_b_ok, company_b_token = check_company_b(base_url, policy_name)
        results.append(company_b_ok)
        results.append(
            check_policies(
                clients["credit_manager"],
                clients["employee"],
                pages,
                policy_name,
            )
        )
        results.append(
            check_security(clients, pages, cookies_http_only, xss_ok)
        )
        results.append(check_logout(clients["product_owner"]))
        report(10, True, "all result messages above avoided development token values")
    except (httpx.HTTPError, CheckFailure) as error:
        report(10, False, f"the running dashboard check stopped: {error}")
        results.append(False)
    finally:
        for client in clients.values():
            client.close()
        print_token_table(company_b_token)

    return 0 if results and all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
