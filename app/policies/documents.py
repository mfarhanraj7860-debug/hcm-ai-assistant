"""Extract and split text from supported policy documents."""

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re

from docx import Document
from pypdf import PdfReader



PDF_TYPE = "application/pdf"
WORD_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
SUPPORTED_FILE_TYPES = {
    PDF_TYPE: ".pdf",
    WORD_TYPE: ".docx",
}
CHUNK_WORDS = 300
CHUNK_OVERLAP_WORDS = 40
SECTION_HEADING = re.compile(r"(?m)^\d+(?:\.\d+)*[.)]\s+[^\n]{3,100}$")


class PolicyDocumentError(ValueError):
    pass


class PolicyFileTooLarge(PolicyDocumentError):
    pass


class PolicyFileTypeUnsupported(PolicyDocumentError):
    pass


@dataclass(frozen=True)
class PolicyUpload:
    file_name: str
    content_type: str
    content: bytes


def extract_pages(upload: PolicyUpload) -> list[tuple[int, str]]:
    """Return readable page text from a PDF or Word document."""

    try:
        if upload.content_type == PDF_TYPE:
            reader = PdfReader(BytesIO(upload.content))
            return [
                (page_number, page.extract_text(extraction_mode="layout") or "")
                for page_number, page in enumerate(reader.pages, start=1)
            ]
        if upload.content_type == WORD_TYPE:
            document = Document(BytesIO(upload.content))
            text = "\n".join(paragraph.text for paragraph in document.paragraphs)
            return [(1, text)]
    except Exception as error:
        raise PolicyDocumentError("Policy file could not be read") from error
    raise PolicyDocumentError("Policy file type is not supported")


def split_pages(
    pages: list[tuple[int, str]], *, policy_name: str | None = None,
    policy_code: str | None = None,
) -> list[tuple[int, str]]:
    """Keep numbered policy sections separate, then split long sections."""

    chunks: list[tuple[int, str]] = []
    current_code = policy_code
    for page_number, text in pages:
        page_header = re.search(r"(?m)^HR-POL-\d{2}(?=\s*[:\-])", text)
        if page_header:
            current_code = page_header.group()
        headings = list(SECTION_HEADING.finditer(text))
        boundaries = [0, *(heading.start() for heading in headings[1:]), len(text)]
        for section_start, section_end in zip(boundaries, boundaries[1:]):
            section = text[section_start:section_end].strip()
            section_code = re.search(r"(?m)^HR-POL-\d{2}(?=\s*[:\-])", section)
            if section_code:
                current_code = section_code.group()
            section_heading = SECTION_HEADING.search(section)
            heading = section_heading.group().strip() if section_heading else "Overview"
            fragments = (
                re.split(r"(?m)(?=^Q:\s*)", section)
                if "Frequently Asked Questions" in heading else [section]
            )
            for fragment in fragments:
                if not fragment.strip() or (
                    len(fragments) > 1 and fragment.strip() == heading
                ):
                    continue
                words = list(re.finditer(r"\S+", fragment))
                start = 0
                while start < len(words):
                    end = min(start + CHUNK_WORDS, len(words))
                    body = fragment[words[start].start():words[end - 1].end()].strip()
                    if policy_name:
                        body = f"{current_code or 'Policy'} | {policy_name} | {heading}\n{body}"
                    chunks.append((page_number, body))
                    if end == len(words):
                        break
                    start = end - CHUNK_OVERLAP_WORDS
    return chunks


def validate_upload(upload: PolicyUpload, max_file_bytes: int) -> None:
    """Validate type, extension, and size before storing a file."""

    if not upload.file_name.strip():
        raise PolicyDocumentError("Policy file name is required")
    if not upload.content:
        raise PolicyDocumentError("Policy file cannot be empty")
    if len(upload.content) > max_file_bytes:
        raise PolicyFileTooLarge("Policy file is larger than the allowed limit")

    expected_suffix = SUPPORTED_FILE_TYPES.get(upload.content_type)
    actual_suffix = Path(upload.file_name).suffix.lower()
    if expected_suffix is None or actual_suffix != expected_suffix:
        raise PolicyFileTypeUnsupported(
            "Policy file must be a PDF or Word document"
        )
    if Path(upload.file_name).name != upload.file_name or any(
        character in upload.file_name for character in ("\r", "\n")
    ):
        raise PolicyDocumentError("Policy file name is invalid")
