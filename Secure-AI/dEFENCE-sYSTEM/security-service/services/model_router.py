import os
import requests
import logging
from abc import ABC, abstractmethod
from typing import Optional

from services.langfuse_service import get_langfuse

LIVE_INFERENCE_URL = os.getenv("LIVE_INFERENCE_URL", "http://127.0.0.1:8083")


# ─────────────────────────────────────────────────────────────────
# Strategy Pattern — inference backends
# Vanadium (V, #23) — hard transition metal → abstract inference strategy
# ─────────────────────────────────────────────────────────────────
class VanadiumInferenceStrategy(ABC):
    """Strategy: Abstract base for any inference backend."""

    @abstractmethod
    def infer(self, prompt: str) -> str:
        pass


class ChromiumLocalInferenceAdapter(VanadiumInferenceStrategy):
    """
    Chromium (Cr, #24) — reflective, hard → Adapter wrapping the local HTTP inference server.
    Adapter: Converts the local REST API into a unified VanadiumInferenceStrategy interface.
    """

    def __init__(self, url: str):
        self._url = url

    def infer(self, prompt: str) -> str:
        """Synchronous HTTP call to the local inference server (NDJSON stream)."""
        try:
            resp = requests.post(
                f"{self._url}/generate",
                json={"prompt": prompt, "max_new_tokens": 256},
                timeout=180,
                stream=True,
            )
            if resp.ok:
                full_text = ""
                for raw_line in resp.iter_lines():
                    if raw_line:
                        try:
                            line = raw_line.decode("utf-8") if isinstance(raw_line, bytes) else raw_line
                            chunk = __import__("json").loads(line)
                            full_text += chunk.get("response", "")
                        except Exception:
                            pass
                return full_text.strip() if full_text.strip() else "[No response generated]"
            return f"[Error {resp.status_code}]: {resp.text[:200]}"
        except requests.exceptions.ConnectionError:
            return "[Error]: Live inference server is not running. Start it with start_complete_system.bat."
        except Exception as e:
            return f"[Error]: {e}"


class AWSBedrockInferenceAdapter(VanadiumInferenceStrategy):
    """
    Adapter wrapping the AWS Bedrock API for MiniMax M2.
    Adapter: Converts the AWS Bedrock boto3 client API into a unified VanadiumInferenceStrategy interface.
    """

    def __init__(self):
        import boto3
        self.model_id = os.getenv("MINIMAX_MODEL_ID", "minimax.minimax-m2.1")
        kwargs = {"region_name": os.getenv("AWS_REGION", "us-east-1")}
        endpoint_url = os.getenv("MINIMAX_ENDPOINT_URL", "").strip() or None
        if endpoint_url:
            kwargs["endpoint_url"] = endpoint_url
        self.client = boto3.client("bedrock-runtime", **kwargs)

    def infer(self, prompt: str) -> str:
        """Synchronous call to AWS Bedrock."""
        import botocore
        import json
        try:
            response = self.client.converse(
                modelId=self.model_id,
                messages=[{"role": "user", "content": [{"text": prompt}]}],
                inferenceConfig={"maxTokens": 512, "temperature": 0.7},
            )
            output_msg = response.get("output", {}).get("message", {})
            contents = output_msg.get("content", [])
            return " ".join(c.get("text", "") for c in contents if "text" in c).strip()
        except botocore.exceptions.ClientError as e:
            code = e.response["Error"]["Code"]
            msg  = e.response["Error"]["Message"]
            if code in ("ValidationException", "UnknownOperationException"):
                return self._fallback_invoke(prompt, json)
            return f"[Bedrock Error {code}]: {msg}"
        except Exception as e:
            return f"[Bedrock Exception]: {e}"

    def _fallback_invoke(self, prompt: str, json_lib) -> str:
        body = json_lib.dumps({
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 512,
            "temperature": 0.7,
        })
        try:
            resp = self.client.invoke_model(
                modelId=self.model_id,
                contentType="application/json",
                accept="application/json",
                body=body,
            )
            result = json_lib.loads(resp["body"].read())
            if "choices" in result:
                return result["choices"][0].get("message", {}).get("content", "")
            if "content" in result:
                c = result["content"]
                return " ".join(x.get("text","") for x in c) if isinstance(c, list) else str(c)
            if "output" in result:
                return str(result["output"])
            return json_lib.dumps(result)
        except Exception as e:
            return f"[InvokeModel Error]: {e}"

# ─────────────────────────────────────────────────────────────────
# Singleton Pattern
# Titanium (Ti, #22) — strong, lightweight, single structural element
# ─────────────────────────────────────────────────────────────────
class TitaniumModelRouter:
    """
    Singleton + Adapter:
    - Singleton ensures only one ModelRouter instance is active (no duplicate model loads).
    - Delegates inference to a swappable VanadiumInferenceStrategy (currently Chromium adapter).
    Routes generation requests to the shared live inference server (port 8083).
    """

    _instance: Optional["TitaniumModelRouter"] = None

    def __new__(cls) -> "TitaniumModelRouter":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        
        # Decide which backend to use based on env var (default to AWS)
        use_aws = os.getenv("USE_AWS_BEDROCK_DEFENSE", "true").lower() == "true"
        
        if use_aws:
            self._strategy: VanadiumInferenceStrategy = AWSBedrockInferenceAdapter()
            self.provider = "aws_bedrock"
        else:
            self._strategy: VanadiumInferenceStrategy = ChromiumLocalInferenceAdapter(LIVE_INFERENCE_URL)
            self.provider = "live_inference"
            
        logging.info(f"[TitaniumModelRouter] Singleton initialized → provider: {self.provider}")

    def set_strategy(self, strategy: VanadiumInferenceStrategy) -> None:
        """Swap the inference backend at runtime (Strategy pattern)."""
        self._strategy = strategy
        logging.info(f"[TitaniumModelRouter] Strategy swapped → {type(strategy).__name__}")

    @property
    def current_provider(self) -> str:
        return self.provider

    async def generate(self, prompt: str, lf_trace=None) -> str:
        """Send prompt to the configured inference strategy and return response."""
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor() as pool:
            try:
                response = await loop.run_in_executor(pool, self._strategy.infer, prompt)
                # Log the LLM generation to Langfuse
                get_langfuse().add_generation(
                    lf_trace,
                    name=f"llm-generate-{self.provider}",
                    prompt=prompt,
                    completion=response,
                    metadata={"provider": self.provider},
                )
                return response
            except Exception as e:
                logging.error(f"[TitaniumModelRouter] Inference call failed: {e}")
                return f"[Error]: Could not reach live inference server — {e}"

    def _call_inference(self, prompt: str) -> str:
        """Backward-compatible sync wrapper."""
        return self._strategy.infer(prompt)


# Backward-compatible alias
ModelRouter = TitaniumModelRouter
