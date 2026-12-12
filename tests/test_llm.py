import io
import json
import urllib.error

import pytest

from etics import llm
from etics.llm import GeminiClient, LLMError, get_llm_client


def _http_error(code, body):
    return urllib.error.HTTPError("url", code, "err", {}, io.BytesIO(json.dumps(body).encode()))


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_extract_text_ignore_la_reflexion():
    data = {"candidates": [{"content": {"parts": [
        {"text": "je réfléchis…", "thought": True}, {"text": '{"findings": []}'}]}}]}
    assert GeminiClient.extract_text(data) == '{"findings": []}'


def test_extract_text_reponse_bloquee():
    with pytest.raises(LLMError, match="SAFETY"):
        GeminiClient.extract_text({"promptFeedback": {"blockReason": "SAFETY"}})


def test_retry_delay_suit_le_conseil_de_l_api():
    assert GeminiClient.retry_delay('{"retryDelay": "12s"}', 0) == 13
    assert GeminiClient.retry_delay("", 2) == 8


def test_complete_reessaie_apres_429_et_envoie_le_mode_json(monkeypatch):
    calls = []

    def fake_urlopen(req, timeout):
        calls.append(json.loads(req.data))
        if len(calls) == 1:
            raise _http_error(429, {"error": {"message": "quota", "details": [{"retryDelay": "0s"}]}})
        return _Resp(json.dumps({"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}).encode())

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    assert GeminiClient("k", "gemini-x").complete("sys", "user", json_output=True) == "ok"
    assert len(calls) == 2
    assert calls[0]["generationConfig"]["responseMimeType"] == "application/json"
    assert calls[0]["systemInstruction"]["parts"][0]["text"] == "sys"


def test_complete_erreur_lisible(monkeypatch):
    def fake_urlopen(req, timeout):
        raise _http_error(403, {"error": {"message": "free tier is not available"}})

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(LLMError, match=r"\(403\) : free tier is not available"):
        GeminiClient("k").complete("s", "u")


def test_get_llm_client_cle_manquante_et_fournisseur_inconnu(monkeypatch):
    monkeypatch.setitem(llm.API_KEYS, "gemini", "")
    with pytest.raises(LLMError, match="GEMINI_API_KEY manquante"):
        get_llm_client("gemini")
    with pytest.raises(LLMError, match="inconnu"):
        get_llm_client("openai")


def test_get_llm_client_gemini(monkeypatch):
    monkeypatch.setitem(llm.API_KEYS, "gemini", "k")
    client = get_llm_client("gemini", "models/gemini-flash-latest")
    assert isinstance(client, GeminiClient) and client.model == "gemini-flash-latest"
