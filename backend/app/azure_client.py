from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

from backend.app.config import Settings


def build_openai_client(settings: Settings) -> OpenAI:
    """Keyless client: Entra ID token fetched fresh per request, no API key."""
    token_provider = get_bearer_token_provider(
        DefaultAzureCredential(), settings.azure_token_scope
    )
    return OpenAI(base_url=settings.azure_openai_base_url, api_key=token_provider)
