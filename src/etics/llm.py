"""Clients LLM : Claude (API Anthropic) ou Gemini (API Google), au choix dans `.env`.

    ETICS_LLM_PROVIDER=anthropic   →  ANTHROPIC_API_KEY
    ETICS_LLM_PROVIDER=gemini      →  GEMINI_API_KEY

Chaque client expose `model` et `complete(system, user, max_tokens, json_output) -> str`.
Pour un autre fournisseur (OpenAI, Mistral, Ollama…), ajouter une classe sur ce modèle.
"""
import json
import re
import time
import urllib.error
import urllib.request

from .config import API_KEYS, DEFAULT_MODELS, KEY_NAMES, LLM_MODEL, LLM_PROVIDER


class LLMError(RuntimeError):
    """Erreur renvoyée par l'API du LLM, avec un message lisible."""


class AnthropicClient:
    def __init__(self, api_key: str, model: str = DEFAULT_MODELS["anthropic"]):
        import anthropic
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model

    def complete(self, system: str, user: str, max_tokens: int = 1500,
                 json_output: bool = False) -> str:
        import anthropic
        try:
            msg = self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
        except anthropic.APIStatusError as e:
            detail = (e.body or {}).get("error", {}).get("message") if isinstance(e.body, dict) else None
            raise LLMError(f"Claude a refusé la requête ({e.status_code}) : "
                           f"{detail or e.message}") from None
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


class GeminiClient:
    """API REST Gemini (generateContent), sans dépendance supplémentaire."""

    URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    RETRY_STATUS = {429, 500, 503}
    # Les modèles Gemini « réfléchissent » avant de répondre et ces tokens sont décomptés
    # du budget de sortie : on prévoit une marge pour que le JSON ne soit pas tronqué.
    THINKING_HEADROOM = 6000

    def __init__(self, api_key: str, model: str = DEFAULT_MODELS["gemini"], max_retries: int = 5,
                 timeout: float = 120):
        self.api_key = api_key
        self.model = model.removeprefix("models/")
        self.max_retries = max_retries
        self.timeout = timeout

    def complete(self, system: str, user: str, max_tokens: int = 1500,
                 json_output: bool = False) -> str:
        config = {"maxOutputTokens": max_tokens + self.THINKING_HEADROOM}
        if json_output:
            config["responseMimeType"] = "application/json"
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": config}
        return self.extract_text(self._post(body))

    def _post(self, body: dict) -> dict:
        req = urllib.request.Request(
            self.URL.format(model=self.model), data=json.dumps(body).encode("utf-8"),
            headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"})
        for attempt in range(self.max_retries + 1):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.load(resp)
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")
                if e.code in self.RETRY_STATUS and attempt < self.max_retries:
                    time.sleep(self.retry_delay(detail, attempt))   # quota / surcharge : on patiente
                    continue
                raise LLMError(f"Gemini a refusé la requête ({e.code}) : "
                               f"{self.error_message(detail)}") from None
        raise LLMError("Gemini : nombre maximal de tentatives atteint.")

    @staticmethod
    def extract_text(data: dict) -> str:
        """Texte de la réponse, sans les parties de « réflexion »."""
        candidates = data.get("candidates") or []
        if not candidates:
            reason = (data.get("promptFeedback") or {}).get("blockReason", "réponse vide")
            raise LLMError(f"Gemini n'a renvoyé aucune réponse ({reason}).")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        return "".join(p.get("text", "") for p in parts if not p.get("thought"))

    @staticmethod
    def error_message(detail: str) -> str:
        try:
            return json.loads(detail)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            return detail[:300]

    @staticmethod
    def retry_delay(detail: str, attempt: int) -> float:
        """Délai conseillé par l'API (RetryInfo « 30s »), sinon attente exponentielle."""
        if m := re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', detail):
            return min(float(m.group(1)) + 1, 90)
        return min(2 ** attempt * 2, 60)


CLIENTS = {"anthropic": AnthropicClient, "gemini": GeminiClient}


def get_llm_client(provider: str = LLM_PROVIDER, model: str | None = None):
    """Client du fournisseur configuré ; erreur explicite si la clé manque."""
    if provider not in CLIENTS:
        raise LLMError(f"ETICS_LLM_PROVIDER inconnu : « {provider} » "
                       f"(valeurs possibles : {', '.join(CLIENTS)}).")
    key = API_KEYS[provider]
    if not key:
        raise LLMError(f"{KEY_NAMES[provider]} manquante : renseignez-la dans .env "
                       "ou utilisez --mode mock.")
    model = model or (LLM_MODEL if provider == LLM_PROVIDER else DEFAULT_MODELS[provider])
    return CLIENTS[provider](key, model)
