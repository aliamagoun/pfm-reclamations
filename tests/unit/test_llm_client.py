"""Client LLM testé avec un faux transport HTTP : aucun modèle requis."""

import json

import httpx
import pytest
from pydantic import BaseModel

from reclamations.config import Settings
from reclamations.llm.client import LLMClient, LLMError


class Answer(BaseModel):
    value: int


MESSAGES = [{"role": "user", "content": "question"}]


def make_client(replies, provider="ollama", **overrides):
    """Chaque élément de `replies` est un texte de réponse ou un code HTTP d'erreur."""
    requests = []
    queue = list(replies)

    def handler(request):
        requests.append(request)
        reply = queue.pop(0)
        if isinstance(reply, int):
            return httpx.Response(reply)
        message = {"message": {"content": reply}}
        return httpx.Response(200, json=message if provider == "ollama" else {"choices": [message]})

    settings = Settings(
        _env_file=None, llm_provider=provider, llm_base_url="http://llm.test/v1", **overrides)
    return LLMClient(settings, transport=httpx.MockTransport(handler)), requests


@pytest.mark.parametrize(("provider", "path", "key"), [
    ("ollama", "/v1/api/chat", "format"),
    ("openai", "/v1/chat/completions", "response_format"),
])
def test_structured_output(provider, path, key):
    client, requests = make_client(['{"value": 3}'], provider, llm_api_key="cle-test")
    assert client.generate_structured(MESSAGES, Answer) == Answer(value=3)
    assert requests[0].url.path == path
    assert key in json.loads(requests[0].content)
    assert requests[0].headers["Authorization"] == "Bearer cle-test"


def test_invalid_output_is_retried_with_feedback():
    client, requests = make_client(["pas du json", '```json\n{"value": 1}\n```'])
    assert client.generate_structured(MESSAGES, Answer).value == 1
    assert "JSON invalide" in json.loads(requests[1].content)["messages"][-1]["content"]


def test_model_sees_the_schema():
    client, requests = make_client(['{"value": 3}'])
    client.generate_structured(MESSAGES, Answer)
    sent = json.loads(requests[0].content)["messages"]
    assert sent[0]["role"] == "system" and '"value"' in sent[0]["content"]
    assert sent[-1] == MESSAGES[0]


def test_gives_up_after_max_retries():
    client, requests = make_client(["x"] * 3, llm_max_retries=2)
    with pytest.raises(LLMError):
        client.generate_structured(MESSAGES, Answer)
    assert len(requests) == 3


def test_server_error_is_retried_but_not_client_error():
    client, _ = make_client([500, "ok"])
    assert client.generate_text(MESSAGES) == "ok"
    client, requests = make_client([404, "ok"])
    with pytest.raises(LLMError):
        client.generate_text(MESSAGES)
    assert len(requests) == 1
