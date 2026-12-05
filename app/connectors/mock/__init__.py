"""JSON-backed credit connector for local development and tests."""

from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
import json
import os
from pathlib import Path
import threading
from typing import Any
from uuid import uuid4

if os.name == "nt":
    import msvcrt
else:
    import fcntl

from app.connectors.base import (
    CompanyEmployeeRecord,
    CompanyRecord,
    EmployeeCreditRecord,
    LedgerEntry,
)


class ConnectorDataError(RuntimeError):
    """Raised when mock credit data is missing or malformed."""


@contextmanager
def _exclusive_file_lock(path: Path) -> Iterator[None]:
    with path.open("a+b") as lock_file:
        if os.name == "nt":
            lock_file.seek(0)
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
        else:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


class MockCreditConnector:
    """Read and write credit data using files under ``mock_data``."""

    def __init__(self, data_directory: Path | None = None) -> None:
        project_root = Path(__file__).resolve().parents[3]
        self.data_directory = data_directory or project_root / "mock_data"
        self.companies_path = self.data_directory / "companies.json"
        self.employees_path = self.data_directory / "employee_credits.json"
        self.ledger_path = self.data_directory / "credit_ledger.jsonl"
        self.prices_path = self.data_directory / "price_list.json"
        self.lock_path = self.data_directory / ".credits.lock"
        self._thread_lock = threading.RLock()
        self._lock_state = threading.local()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Prevent concurrent mock credit writes from overlapping."""

        self.data_directory.mkdir(parents=True, exist_ok=True)
        with self._thread_lock:
            depth = getattr(self._lock_state, "depth", 0)
            lock = _exclusive_file_lock(self.lock_path) if depth == 0 else nullcontext()
            with lock:
                self._lock_state.depth = depth + 1
                try:
                    yield
                finally:
                    self._lock_state.depth = depth

    def get_company(self, company_id: str) -> CompanyRecord | None:
        with self.transaction():
            companies = self._read_json_list(self.companies_path)
            return next(
                (company.copy() for company in companies if company["id"] == company_id),
                None,
            )

    def list_companies(self) -> list[CompanyRecord]:
        with self.transaction():
            return [
                company.copy()
                for company in self._read_json_list(self.companies_path)
            ]

    def register_company(self, name: str) -> CompanyRecord:
        with self.transaction():
            companies = self._read_json_list(self.companies_path)
            company: CompanyRecord = {
                "id": f"company-{uuid4()}",
                "name": name,
                "credit_pool": 0,
            }
            companies.append(company)
            self._write_json(self.companies_path, companies)
            return company.copy()

    def register_employee(self, company_id: str, name: str) -> CompanyEmployeeRecord:
        with self.transaction():
            if self.get_company(company_id) is None:
                raise ConnectorDataError("Company was not found")
            employees = self._read_json_list(self.employees_path)
            user_id = f"employee-{uuid4()}"
            employees.append({
                "user_id": user_id,
                "name": name,
                "company_id": company_id,
                "role": "employee",
                "balance": 0,
            })
            self._write_json(self.employees_path, employees)
            return {"id": user_id, "name": name, "role": "employee", "credit_balance": 0}

    def list_company_employees(
        self,
        company_id: str,
    ) -> list[CompanyEmployeeRecord]:
        with self.transaction():
            employees = self._read_json_list(self.employees_path)
            return [
                {
                    "id": employee["user_id"],
                    "name": employee["name"],
                    "role": employee["role"],
                    "credit_balance": employee["balance"],
                }
                for employee in employees
                if employee["company_id"] == company_id
            ]

    def get_employee_balance(self, user_id: str) -> EmployeeCreditRecord | None:
        with self.transaction():
            employees = self._read_json_list(self.employees_path)
            return next(
                (employee.copy() for employee in employees if employee["user_id"] == user_id),
                None,
            )

    def save_company_pool(self, company_id: str, balance: int) -> None:
        if type(balance) is not int or balance < 0:
            raise ConnectorDataError("Company credit pool cannot be negative")
        with self.transaction():
            companies = self._read_json_list(self.companies_path)
            company = next(
                (item for item in companies if item["id"] == company_id),
                None,
            )
            if company is None:
                raise ConnectorDataError(f"Company '{company_id}' was not found")
            company["credit_pool"] = balance
            self._write_json(self.companies_path, companies)

    def save_employee_balance(self, user_id: str, balance: int) -> None:
        if type(balance) is not int or balance < 0:
            raise ConnectorDataError("Employee credit balance cannot be negative")
        with self.transaction():
            employees = self._read_json_list(self.employees_path)
            employee = next(
                (item for item in employees if item["user_id"] == user_id),
                None,
            )
            if employee is None:
                raise ConnectorDataError(f"Employee '{user_id}' was not found")
            employee["balance"] = balance
            self._write_json(self.employees_path, employees)

    def append_ledger_entry(self, entry: LedgerEntry) -> None:
        with self.transaction():
            with self.ledger_path.open("a", encoding="utf-8") as ledger_file:
                ledger_file.write(json.dumps(entry, separators=(",", ":")) + "\n")
                ledger_file.flush()
                os.fsync(ledger_file.fileno())

    def get_ledger_entries(self) -> list[LedgerEntry]:
        with self.transaction():
            if not self.ledger_path.exists():
                return []

            entries: list[LedgerEntry] = []
            with self.ledger_path.open(encoding="utf-8") as ledger_file:
                for line_number, line in enumerate(ledger_file, start=1):
                    if not line.strip():
                        continue
                    try:
                        entries.append(json.loads(line))
                    except json.JSONDecodeError as error:
                        raise ConnectorDataError(
                            f"Invalid ledger line {line_number}"
                        ) from error
            return entries

    def get_price_list(self) -> dict[str, int]:
        with self.transaction():
            data = self._read_json(self.prices_path)
            if not isinstance(data, dict):
                raise ConnectorDataError("Price list must be a JSON object")
            return data.copy()

    def _read_json_list(self, path: Path) -> list[dict[str, Any]]:
        data = self._read_json(path)
        if not isinstance(data, list):
            raise ConnectorDataError(f"{path.name} must contain a JSON list")
        return data

    def _read_json(self, path: Path) -> Any:
        try:
            with path.open(encoding="utf-8") as data_file:
                return json.load(data_file)
        except (OSError, json.JSONDecodeError) as error:
            raise ConnectorDataError(f"Could not read {path.name}") from error

    def _write_json(self, path: Path, data: Any) -> None:
        temporary_path = path.with_suffix(f"{path.suffix}.tmp")
        try:
            with temporary_path.open("w", encoding="utf-8") as data_file:
                json.dump(data, data_file, indent=2)
                data_file.write("\n")
                data_file.flush()
                os.fsync(data_file.fileno())
            temporary_path.replace(path)
        except OSError as error:
            raise ConnectorDataError(f"Could not write {path.name}") from error


__all__ = ["ConnectorDataError", "MockCreditConnector"]
