"""Phase 1 check: confirm keyless Entra ID auth reaches the Foundry chat and
embedding deployments. Run after `az login`; no API key is read or accepted.
"""

from backend.app.azure_client import build_openai_client
from backend.app.config import get_settings


def main() -> int:
    settings = get_settings()
    client = build_openai_client(settings)

    print(f"Base URL: {settings.azure_openai_base_url}")
    print(f"Token scope: {settings.azure_token_scope}")

    print("\n--- Embedding call ---")
    embedding_response = client.embeddings.create(
        model=settings.embedding_deployment,
        input="Malaria is preventable and curable.",
    )
    vector = embedding_response.data[0].embedding
    print(f"Vector length: {len(vector)}")
    assert len(vector) == 1536, f"expected 1536 dimensions, got {len(vector)}"

    print("\n--- Chat call ---")
    chat_kwargs = {
        "model": settings.chat_deployment,
        "messages": [{"role": "user", "content": "Reply with the single word: pong"}],
    }
    if settings.chat_temperature is not None:
        chat_kwargs["temperature"] = settings.chat_temperature
    chat_response = client.chat.completions.create(**chat_kwargs)
    reply = chat_response.choices[0].message.content
    print(f"Reply: {reply!r}")
    assert reply, "expected a non-empty chat reply"

    print("\nPhase 1 checks passed: vector length 1536, chat reply received, no API key used.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
