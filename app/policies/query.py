"""Words that identify the topic of a policy question."""

import re


FILLER_WORDS = frozenset({
    "about", "and", "are", "because", "can", "does", "explain", "for", "get", "give",
    "how", "many", "much", "off", "please", "policy", "policies", "show",
    "rules", "take", "tell", "the", "time", "what", "when", "where", "which",
    "with", "your",
    "baare", "baaray", "bare", "barey", "baray", "bary", "batao",
    "bataiye", "batain", "btaao", "btao", "hai", "hain", "hota",
    "hoti", "hote", "kitna", "kitni", "kitne", "milta", "milti",
    "milte", "mera", "mere", "meri", "mujhe", "kya",
})

ROMAN_URDU_TERMS = {
    "bimari": "sick",
    "bemari": "sick",
    "chutti": "leave",
    "chutiyan": "leave",
    "chuttiyan": "leave",
    "din": "days",
    "salana": "annual",
    "salaana": "annual",
    "unwell": "illness",
    "vacation": "annual",
    "vacations": "annual",
}

_TYPO_FIXES = {"polices": "policies", "probabtion": "probation", "attendence": "attendance"}
_QUERY_EXPANSIONS = {
    "probation": ("period", "duration", "extension", "confirmation"),
    "resignation": ("notice", "period", "exit"),
    "late": ("arrival", "charges"),
    "lateness": ("late", "arrival", "grace", "time"),
    "daily": ("salary", "calculation"),
}


def normalize_question(question: str) -> str:
    """Normalize spacing and common policy typos without changing display text."""

    normalized = " ".join(question.strip()[:1000].split())
    for typo, correction in _TYPO_FIXES.items():
        normalized = re.sub(rf"\b{typo}\b", correction, normalized, flags=re.IGNORECASE)
    return normalized


def rewrite_follow_up(question: str, previous_question: str | None) -> str:
    """Resolve a short topic switch using the preceding user question."""

    if not previous_question:
        return question
    match = re.fullmatch(
        r"(?:what|how) about ([\w-]+(?:\s+[\w-]+){0,3})\??",
        question.strip(), flags=re.IGNORECASE,
    )
    if not match:
        return question
    topic = match.group(1)
    if len(re.findall(r"\bleaves?\b", previous_question, flags=re.IGNORECASE)) == 1 and re.search(
        r"\bleaves?$", topic, flags=re.IGNORECASE
    ):
        def replace_leave(found: re.Match[str]) -> str:
            return re.sub(r"leaves?$", found.group(1), topic, flags=re.IGNORECASE)

        rewritten = re.sub(
            r"\b(?:(?:annual|sick|casual|maternity|paternity|paid|unpaid)\s+)?(leaves?)\b",
            replace_leave, previous_question, count=1, flags=re.IGNORECASE,
        )
        if rewritten != previous_question:
            if (re.search(r"^how many\b", rewritten, flags=re.IGNORECASE)
                and re.search(r"\bannual\s+leaves?\b", previous_question, flags=re.IGNORECASE)
                and not re.search(r"\b(?:year|annually)\b", rewritten, flags=re.IGNORECASE)):
                rewritten = rewritten.rstrip(" ?") + " per year?"
            return rewritten
    return f"What does the policy say about {topic}?"


def rewrite_queries(question: str) -> list[str]:
    """Produce compact standalone retrieval queries without adding policy facts."""

    normalized = normalize_question(question)
    terms = search_terms(normalized).split()
    terms = [term for term in terms if term not in {
        "could", "would", "you", "this", "company", "employee", "know", "through", "me", "i", "my",
    }]
    if not terms:
        return [normalized]
    expanded = terms[:]
    for term in terms:
        for synonym in _QUERY_EXPANSIONS.get(term, ()):
            if synonym not in expanded:
                expanded.append(synonym)
    primary = " ".join(expanded[:10])
    if len(terms) <= 2 and any(term in {"leave", "salary", "notice", "benefits"} for term in terms):
        return [primary, " ".join((*terms, *"eligibility duration conditions".split()))]
    return [primary]


def is_policy_catalog_question(question: str) -> bool:
    """Recognize requests to list available policies rather than search their text."""

    normalized = " ".join(re.findall(r"\w+", normalize_question(question).casefold()))
    return bool(
        ("pdf" not in normalized.split() and re.search(r"\bhow many policies\b", normalized))
        or re.search(r"\bwhat can (?:you do|i ask)\b", normalized)
        or re.search(r"\b(?:list|show)(?:\s+me)?(?:\s+the)?(?:\s+available)?(?:\s+company)?\s+policies\b", normalized)
        or re.search(r"\b(?:what|which)\s+(?:company\s+)?policies(?:\s+(?:do\s+we\s+have|are\s+available|are\s+there|exist))?$", normalized)
        or re.search(r"\bany\s+(?:company\s+)?policy\b", normalized)
        or re.search(r"\b(?:are|is)\s+there\s+(?:any\s+)?polic(?:y|ies)\b", normalized)
    )


def is_pdf_policy_count_question(question: str) -> bool:
    """Recognize a count of policy documents in the current PDF."""

    normalized = question.casefold()
    return (
        bool(re.search(r"\b(?:how many|number of|count)\b", normalized))
        and bool(re.search(r"\bpolic(?:y|ies)\b", normalized))
        and bool(re.search(r"\b(?:pdf|document|file)\b", normalized))
    )


def search_terms(question: str) -> str:
    """Keep meaningful words for matching a question to policy text."""

    words = re.findall(r"\w+", question.casefold())
    terms: list[str] = []
    for word in words:
        if len(word) <= 2 or word in FILLER_WORDS:
            continue
        term = ROMAN_URDU_TERMS.get(word, word)
        if term not in terms and len(" ".join((*terms, term))) <= 200:
            terms.append(term)
    return " ".join(terms)
