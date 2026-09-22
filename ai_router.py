import json
import time
import logging
from datetime import datetime, date
from typing import Any, Optional, Type
from dataclasses import dataclass
from filelock import FileLock
from config import LLM_TIMEOUT_SEC, LLM_COOLDOWN_SEC

logger = logging.getLogger(__name__)

class TokenBucket:
    def __init__(self, rate: float = 0.8, capacity: int = 1, safety_margin: float = 0.7):
        self.rate = rate * safety_margin
        self.capacity = capacity
        self.tokens = capacity
        self.last_update = time.monotonic()
        self.skip_count = 0

    def consume(self, tokens: int = 1) -> bool:
        now = time.monotonic()
        elapsed = now - self.last_update
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last_update = now
        if self.tokens >= tokens:
            self.tokens -= tokens
            self.skip_count = 0
            return True
        self.skip_count += 1
        return False

_rate_limiter = TokenBucket()

def log_api_saved():
    try:
        with FileLock("api_tracker.json.lock", timeout=3):
            try:
                with open("api_tracker.json", "r") as f:
                    data = json.load(f)
            except:
                data = {"tokens_saved": 0, "date": str(date.today())}
            if data.get("date") != str(date.today()):
                data = {"tokens_saved": 0, "date": str(date.today())}
            data["tokens_saved"] += 1
            with open("api_tracker.json", "w") as f:
                json.dump(data, f, indent=2)
    except:
        pass

@dataclass
class ProviderStats:
    consecutive_failures: int = 0
    circuit_breaker_until: float = 0
    total_calls: int = 0
    total_errors: int = 0

class OllamaClient:
    def __init__(self):
        from config import OLLAMA_BASE_URL, OLLAMA_MODEL
        self.base_url = OLLAMA_BASE_URL.rstrip("/")
        self.model = OLLAMA_MODEL
        self._available = None

    def _check_available(self) -> bool:
        if self._available is not None:
            return self._available
        try:
            import urllib.request
            req = urllib.request.Request(f"{self.base_url}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=3):
                self._available = True
                return True
        except Exception:
            self._available = False
            return False

    @property
    def available(self) -> bool:
        return self._check_available()

    def generate(self, prompt: str, temperature: float = 0.2, max_tokens: int = 1024,
                 response_schema: Optional[Type] = None) -> Optional[str]:
        if not self._check_available():
            return None
        payload = {
            "model": self.model,
            "prompt": prompt,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if response_schema is not None:
            payload["format"] = "json"
        try:
            import urllib.request
            data = json.dumps(payload).encode()
            req = urllib.request.Request(
                f"{self.base_url}/api/generate",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=LLM_TIMEOUT_SEC) as resp:
                result = json.loads(resp.read().decode())
                return result.get("response")
        except Exception as e:
            logger.warning(f"Ollama error: {e}")
            return None

    def generate_chat(self, messages: list, temperature: float = 0.2,
                      max_tokens: int = 1024) -> Optional[str]:
        if not self._check_available():
            return None
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        try:
            import urllib.request
            data = json.dumps(payload).encode()
            req = urllib.request.Request(
                f"{self.base_url}/api/chat",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=LLM_TIMEOUT_SEC) as resp:
                result = json.loads(resp.read().decode())
                return result.get("message", {}).get("content")
        except Exception as e:
            logger.warning(f"Ollama chat error: {e}")
            return None

class NvidiaNIMClient:
    def __init__(self):
        from config import NVIDIA_API_KEY
        self.api_key = NVIDIA_API_KEY
        self.base_url = "https://integrate.api.nvidia.com/v1"
        self._client = None

    def _get_client(self):
        if self._client is None and self.api_key:
            try:
                from openai import OpenAI
                self._client = OpenAI(
                    base_url=self.base_url,
                    api_key=self.api_key,
                    timeout=LLM_TIMEOUT_SEC,
                    max_retries=0
                )
            except Exception as e:
                logger.warning(f"Failed to init NVIDIA client: {e}")
        return self._client

    @property
    def available(self) -> bool:
        return bool(self.api_key) and self._get_client() is not None

    def generate(self, prompt: str, model: str = "meta/llama-3.1-70b-instruct",
                 temperature: float = 0.2, max_tokens: int = 1024,
                 response_schema: Optional[Type] = None) -> Optional[str]:
        if not self.available:
            return None
        client = self._get_client()
        if client is None:
            return None
        kwargs = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_schema is not None:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": response_schema.__name__,
                    "schema": response_schema.model_json_schema(),
                    "strict": True,
                }
            }
        try:
            response = client.chat.completions.create(**kwargs)
            return response.choices[0].message.content
        except Exception as e:
            err_str = str(e)
            logger.warning(f"NVIDIA API error: {err_str}")
            if "403" in err_str:
                logger.warning("  NVIDIA API key was rejected (403 Forbidden).")
            return None

class GeminiClient:
    def __init__(self):
        import os
        self.api_key = os.getenv("GEMINI_API_KEY", "")
        self._client = None

    def _get_client(self):
        if self._client is None and self.api_key:
            try:
                from google import genai
                self._client = genai.Client(api_key=self.api_key)
            except Exception as e:
                logger.warning(f"Failed to init Gemini client: {e}")
        return self._client

    @property
    def available(self) -> bool:
        return bool(self.api_key) and self._get_client() is not None

    def generate(self, prompt: str, model: str = "gemini-2.5-flash",
                 temperature: float = 0.2, max_tokens: int = 1024,
                 response_schema: Optional[Type] = None) -> Optional[str]:
        if not self.available:
            return None
        client = self._get_client()
        if client is None:
            return None
        try:
            if response_schema is not None:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config={
                        "response_mime_type": "application/json",
                        "response_schema": response_schema,
                        "temperature": temperature,
                        "max_output_tokens": max_tokens,
                    }
                )
            else:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config={
                        "temperature": temperature,
                        "max_output_tokens": max_tokens,
                    }
                )
            return response.text
        except Exception as e:
            logger.warning(f"Gemini API error: {e}")
            return None

class RouteManager:
    def __init__(self):
        self.ollama = OllamaClient()
        self.nvidia = NvidiaNIMClient()
        self.gemini = GeminiClient()
        self.stats = {
            "ollama": ProviderStats(),
            "nvidia": ProviderStats(),
            "gemini": ProviderStats(),
        }
        self._last_provider = None

    def _is_circuit_open(self, name: str) -> bool:
        stats = self.stats[name]
        if time.time() < stats.circuit_breaker_until:
            return True
        return False

    def _record_success(self, name: str):
        stats = self.stats[name]
        stats.consecutive_failures = 0
        stats.total_calls += 1

    def _record_failure(self, name: str):
        stats = self.stats[name]
        stats.consecutive_failures += 1
        stats.total_calls += 1
        stats.total_errors += 1
        if stats.consecutive_failures >= 3:
            stats.circuit_breaker_until = time.time() + LLM_COOLDOWN_SEC
            logger.warning(f"  [CIRCUIT BREAKER] {name} tripped for {LLM_COOLDOWN_SEC}s")

    def generate(self, prompt: str, schema: Optional[Type] = None,
                 temperature: float = 0.2, max_tokens: int = 1024) -> Optional[Any]:
        return None

    def generate_text(self, prompt: str, temperature: float = 0.2,
                      max_tokens: int = 1024) -> Optional[str]:
        return None

    def get_route_status(self) -> str:
        parts = []
        for name in ["ollama", "nvidia", "gemini"]:
            client = getattr(self, name)
            available = "OK" if client.available else "DOWN"
            cb = " [CB]" if self._is_circuit_open(name) else ""
            stats = self.stats[name]
            parts.append(f"{name}={available}{cb}(errs={stats.total_errors})")
        return f"RouteManager: {' | '.join(parts)} | last: {self._last_provider}"

_router_instance: Optional[RouteManager] = None

def get_router() -> RouteManager:
    global _router_instance
    if _router_instance is None:
        _router_instance = RouteManager()
    return _router_instance
