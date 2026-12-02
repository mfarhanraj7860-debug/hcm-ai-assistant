"""Words that identify the topic of a policy question."""

import re


FILLER_WORDS = frozenset({
    "about", "and", "are", "because", "can", "does", "for", "get", "give",
    "how", "many", "much", "off", "please", "policy", "policies", "show",
    "take", "tell", "the", "time", "what", "when", "where", "which",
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
