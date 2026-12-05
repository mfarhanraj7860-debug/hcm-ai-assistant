"""Policy labels for catalog responses; availability comes from active documents."""

import json
from pathlib import Path
import re


CATALOG: dict[str, str] = json.loads(Path(__file__).with_name("catalog.json").read_text())
EXAMPLES = (
    "What is the probation period?",
    "How many annual leave days do I get?",
    "How is daily salary calculated?",
)


def policy_code(*values: str) -> str | None:
    for value in values:
        match = re.search(r"HR-POL-\d{2}", value, flags=re.IGNORECASE)
        if match:
            return match.group().upper()
    return None


def format_catalog(active: list[dict]) -> str:
    """List only the policies indexed and active for this company."""

    entries = []
    seen = set()
    for policy in active:
        name = policy.get("policy_name", policy.get("name", ""))
        code = policy.get("policy_code") or policy_code(policy.get("file_name", ""), name)
        key = code or name
        if key in seen:
            continue
        seen.add(key)
        label = CATALOG.get(code, name) if code else name
        entries.append(f"{code}: {label}" if code else label)
    if not entries:
        return "No active HR policies are indexed for your company yet."
    examples = " ".join(f"{number}. {question}" for number, question in enumerate(EXAMPLES, 1))
    return f"I can answer questions on {len(entries)} HR policies:\n" + "\n".join(entries) + f"\nExample questions: {examples}"
