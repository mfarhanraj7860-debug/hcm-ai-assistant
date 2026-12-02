"""Make one harmless Gemini embedding request."""

import asyncio
import sys

from app.config import get_settings
from app.policies.embeddings import EmbeddingError, embed_texts


TEST_SENTENCE = "This is a harmless embedding connectivity test."


async def check_gemini() -> int:
    settings = get_settings()
    try:
        vectors = await embed_texts(
            [TEST_SENTENCE],
            input_type="document",
        )
    except EmbeddingError as error:
        print(f"ERROR: {error}")
        return 1
    except Exception:
        print("ERROR: Gemini connectivity check failed.")
        return 1

    vector_size = len(vectors[0])
    if vector_size != settings.gemini_embedding_dimensions:
        print(
            "ERROR: Gemini returned vector size "
            f"{vector_size}; expected {settings.gemini_embedding_dimensions}."
        )
        return 1

    print(f"OK: vector size {vector_size}")
    return 0


def main() -> int:
    return asyncio.run(check_gemini())


if __name__ == "__main__":
    sys.exit(main())
