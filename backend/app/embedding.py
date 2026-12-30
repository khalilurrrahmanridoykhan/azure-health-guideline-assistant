from openai import OpenAI

BATCH_SIZE = 100


def embed_texts(client: OpenAI, deployment: str, texts: list[str]) -> list[list[float]]:
    """Embed in batches. Retries on rate limits via the SDK's built-in
    exponential backoff (max_retries set on the client).
    """
    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start : start + BATCH_SIZE]
        response = client.with_options(max_retries=5).embeddings.create(
            model=deployment, input=batch
        )
        vectors.extend(item.embedding for item in response.data)
    return vectors


def embed_one(client: OpenAI, deployment: str, text: str) -> list[float]:
    return embed_texts(client, deployment, [text])[0]
