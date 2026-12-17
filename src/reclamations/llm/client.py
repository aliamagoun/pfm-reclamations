"""Client LLM unique : Ollama local ou toute API compatible OpenAI, selon .env."""

import json

import httpx
from pydantic import BaseModel, ValidationError

from reclamations.config import Settings, get_settings

Message = dict[str, str]


class LLMError(RuntimeError):
    """Échec définitif d'un appel LLM (réseau ou sortie invalide)."""


class LLMClient:
    def __init__(
        self,
        settings: Settings | None = None,
        model: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.model = model or self.settings.llm_model
        headers = {}
        if key := self.settings.llm_api_key.get_secret_value():
            headers["Authorization"] = f"Bearer {key}"
        self._http = httpx.Client(
            base_url=self.settings.llm_base_url,
            timeout=self.settings.llm_timeout_s,
            headers=headers,
            transport=transport,
        )

    def generate_text(self, messages: list[Message]) -> str:
        """Génère un texte libre."""
        return self._chat(messages, schema=None)

    def generate_structured[T: BaseModel](self, messages: list[Message], schema: type[T]) -> T:
        """Génère un objet conforme au schéma ; en cas d'échec, renvoie l'erreur au modèle."""
        # Ollama contraint la sortie mais ne montre pas le schéma au modèle : sans ce rappel,
        # il choisit parmi des valeurs qu'il ne connaît pas et se trompe souvent.
        schema_text = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        instruction = f"Réponds uniquement en JSON conforme à ce schéma : {schema_text}"
        if messages[0]["role"] == "system":  # un seul message système, mieux géré par les modèles
            instruction = f"{messages[0]['content']}\n\n{instruction}"
            messages = messages[1:]
        messages = [{"role": "system", "content": instruction}, *messages]
        conversation = list(messages)
        last_error: ValidationError | None = None
        for _ in range(self.settings.llm_max_retries + 1):
            raw = self._chat(conversation, schema=schema)
            try:
                return schema.model_validate_json(_strip_code_fence(raw))
            except ValidationError as error:
                last_error = error
                details = json.dumps(
                    error.errors(include_url=False, include_input=False, include_context=False),
                    ensure_ascii=False,
                )
                conversation = [
                    *messages,
                    {"role": "assistant", "content": raw},
                    {
                        "role": "user",
                        "content": f"JSON invalide : {details}. Renvoie seulement le JSON corrigé.",
                    },
                ]
        raise LLMError(f"Sortie non conforme à {schema.__name__}") from last_error

    def _chat(self, messages: list[Message], schema: type[BaseModel] | None) -> str:
        if self.settings.llm_provider == "ollama":
            path, payload = self._ollama_request(messages, schema)
        else:
            path, payload = self._openai_request(messages, schema)
        # Seules les erreurs réseau et 5xx sont réessayées : une erreur 4xx ne se corrige pas seule.
        for attempt in range(self.settings.llm_max_retries + 1):
            try:
                response = self._http.post(path, json=payload)
                response.raise_for_status()
                body = response.json()
                if self.settings.llm_provider == "ollama":
                    return body["message"]["content"]
                return body["choices"][0]["message"]["content"] or ""
            except httpx.HTTPError as error:
                is_client_error = (
                    isinstance(error, httpx.HTTPStatusError) and error.response.status_code < 500
                )
                if is_client_error or attempt == self.settings.llm_max_retries:
                    raise LLMError(f"Appel LLM impossible : {error}") from error
            except (KeyError, IndexError, ValueError) as error:
                raise LLMError("Réponse LLM inattendue") from error
        raise AssertionError("inatteignable")

    def _ollama_request(self, messages: list[Message], schema: type[BaseModel] | None):
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": self.settings.llm_temperature,
                "num_ctx": self.settings.llm_num_ctx,
            },
        }
        if schema:
            payload["format"] = schema.model_json_schema()
        return "/api/chat", payload

    def _openai_request(self, messages: list[Message], schema: type[BaseModel] | None):
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.settings.llm_temperature,
        }
        if schema:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()},
            }
        return "chat/completions", payload


def _strip_code_fence(raw: str) -> str:
    """Retire un éventuel bloc ```json ... ``` ajouté par le modèle."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
    return text
