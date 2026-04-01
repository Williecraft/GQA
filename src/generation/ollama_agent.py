"""Thin wrapper around the Ollama generation endpoint used by the RAG pipeline."""

import json

import requests

from config.settings import Settings, get_settings


class OllamaAgent:
    def __init__(self, api_key: str, name: str | None = None):
        self.name = name or "ollama"
        self.api_key = api_key

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "OllamaAgent":
        cfg = settings or get_settings()
        api_key_path = cfg.api_key_path()
        with open(api_key_path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        api_key = payload.get("Ollama", "").strip()
        if not api_key:
            raise RuntimeError(f"找不到 Ollama API key: {api_key_path}")
        return cls(api_key=api_key, name="Ollama")

    def query(self, prompt: str, model: str = "llama3.1:8b-instruct-fp16") -> str:
        url = "https://ollama.nlpnchu.org/api/generate"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
        }

        last_error = None
        for _ in range(3):
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=180)
                response.raise_for_status()
                data = response.json()
                return data["response"].strip()
            except Exception as e:
                last_error = e
                print("Generator error:", e)

        return f"目前生成器暫時無法回應，請稍後再試。錯誤: {last_error}"
