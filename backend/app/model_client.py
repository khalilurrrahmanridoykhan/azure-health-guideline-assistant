from openai import OpenAI, omit

from backend.app import telemetry
from backend.app.answer import MAX_ANSWER_TOKENS, MODEL_MAX_RETRIES, MODEL_TIMEOUT_SECONDS
from backend.app.config import Settings
from backend.app.schemas import ModelAnswer


class OpenAIAnswerModel:
    """The real AnswerModel, used by the API. Tests use a fake instead so
    they never need Azure access (see build brief, CI rule: unit tests run
    with a fake model).
    """

    def __init__(self, client: OpenAI, settings: Settings):
        self._client = client
        self._settings = settings

    def ask(self, system_prompt: str, user_message: str) -> ModelAnswer:
        completion = self._client.with_options(
            timeout=MODEL_TIMEOUT_SECONDS, max_retries=MODEL_MAX_RETRIES
        ).chat.completions.parse(
            model=self._settings.chat_deployment,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            response_format=ModelAnswer,
            max_tokens=MAX_ANSWER_TOKENS,
            temperature=self._settings.chat_temperature
            if self._settings.chat_temperature is not None
            else omit,
        )
        if completion.usage is not None:
            telemetry.record_tokens(completion.usage.prompt_tokens, completion.usage.completion_tokens)

        message = completion.choices[0].message
        if message.parsed is None:
            # Refused or failed to match the schema - treat as "nothing usable".
            return ModelAnswer(status="not_found", claims=[])
        return message.parsed
