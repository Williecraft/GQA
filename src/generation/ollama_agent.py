"""Thin wrapper around the Ollama generation endpoint used by the RAG pipeline."""

import json

import requests

from config.settings import Settings, get_settings


class OllamaAgent:
    def __init__(
        self,
        api_key: str,
        name: str | None = None,
        endpoint: str = "https://ollama.nlpnchu.org/api/generate",
        tags_endpoint: str = "https://ollama.nlpnchu.org/api/tags",
        timeout: int = 180,
    ):
        self.name = name or "ollama"
        self.api_key = api_key
        self.endpoint = endpoint
        self.tags_endpoint = tags_endpoint
        self.timeout = timeout

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "OllamaAgent":
        cfg = settings or get_settings()
        api_key_path = cfg.api_key_path()
        with open(api_key_path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        api_key = payload.get("Ollama", "").strip()
        if not api_key:
            raise RuntimeError(f"找不到 Ollama API key: {api_key_path}")
        return cls(
            api_key=api_key,
            name="Ollama",
            endpoint=getattr(cfg, "query_gen_endpoint", "https://ollama.nlpnchu.org/api/generate"),
            tags_endpoint=getattr(cfg, "query_gen_tags_endpoint", "https://ollama.nlpnchu.org/api/tags"),
            timeout=getattr(cfg, "query_gen_request_timeout", 180),
        )

    def _headers(self) -> dict:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

    def query(self, prompt: str, model: str = "llama3.1:8b-instruct-fp16") -> str:
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
        }

        last_error = None
        for _ in range(3):
            try:
                response = requests.post(
                    self.endpoint, headers=self._headers(), json=payload, timeout=self.timeout
                )
                response.raise_for_status()
                data = response.json()
                return data["response"].strip()
            except Exception as e:
                last_error = e
                print("Generator error:", e)

        return f"目前生成器暫時無法回應，請稍後再試。錯誤: {last_error}"

    def generate_json(
        self,
        prompt: str,
        model: str = "llama3.1:8b-instruct-fp16",
        temperature: float = 0.4,
    ) -> str:
        """向 Ollama 要求 JSON 格式輸出。回傳 raw response 字串（呼叫端自行解析）。"""
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": temperature},
        }
        response = requests.post(
            self.endpoint, headers=self._headers(), json=payload, timeout=self.timeout
        )
        response.raise_for_status()
        return response.json()["response"].strip()

    def list_models(self) -> list[str]:
        """列出 Ollama server 上可用的模型名稱。"""
        response = requests.get(self.tags_endpoint, headers=self._headers(), timeout=30)
        response.raise_for_status()
        data = response.json()
        return [m.get("name", "") for m in data.get("models", [])]

    def has_model(self, model: str) -> bool:
        try:
            models = self.list_models()
        except Exception:
            return True  # 無法查詢時不擋，讓實際 query 時再報錯
        return any(m == model or m.startswith(model + ":") for m in models)
