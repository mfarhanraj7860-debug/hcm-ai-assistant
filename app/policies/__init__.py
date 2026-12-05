"""Policy storage and search services."""

from app.policies.documents import PolicyDocumentError, PolicyUpload
from app.policies.embeddings import (
    EmbeddingError,
    Embedder,
    embed_texts,
    ensure_embedding_column_size,
)
from app.policies.service import (
    PolicyError,
    PolicyInputError,
    PolicyFileTooLargeError,
    PolicyFileTypeError,
    PolicyNotFound,
    PolicyPermissionDenied,
    activate_policy,
    active_policy_catalog,
    active_chunk_count,
    active_pdf_policies,
    get_policy_document,
    list_policies,
    search_policies,
    upload_policy,
)
from app.policies.storage import read_policy_file, save_policy_file

__all__ = [
    "EmbeddingError",
    "Embedder",
    "PolicyDocumentError",
    "PolicyError",
    "PolicyInputError",
    "PolicyFileTooLargeError",
    "PolicyFileTypeError",
    "PolicyNotFound",
    "PolicyPermissionDenied",
    "PolicyUpload",
    "activate_policy",
    "active_policy_catalog",
    "active_chunk_count",
    "active_pdf_policies",
    "embed_texts",
    "ensure_embedding_column_size",
    "get_policy_document",
    "list_policies",
    "read_policy_file",
    "save_policy_file",
    "search_policies",
    "upload_policy",
]
