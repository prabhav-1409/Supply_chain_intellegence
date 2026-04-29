"""LLM singleton using Ollama via LangChain."""
import json
import logging
from typing import Any

from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage
from app.config import settings

logger = logging.getLogger(__name__)

_llm: ChatOllama | None = None


def get_llm() -> ChatOllama:
    global _llm
    if _llm is None:
        _llm = ChatOllama(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            temperature=0.1,
            format="json",
        )
    return _llm


async def generate_structured(system: str, user: str, retries: int = 3) -> dict[str, Any]:
    """Call LLM and parse JSON response with retry logic."""
    llm = get_llm()
    for attempt in range(retries):
        try:
            response = await llm.ainvoke([
                SystemMessage(content=system),
                HumanMessage(content=user),
            ])
            text = response.content.strip()
            # Strip markdown fences if present
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            return json.loads(text)
        except json.JSONDecodeError as e:
            logger.warning(f"JSON parse error attempt {attempt + 1}: {e}")
            if attempt == retries - 1:
                raise
        except Exception as e:
            logger.error(f"LLM error attempt {attempt + 1}: {e}")
            if attempt == retries - 1:
                raise
    return {}


async def check_ollama_health() -> bool:
    """Returns True if Ollama is reachable."""
    import httpx
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(f"{settings.ollama_base_url}/api/tags")
            return r.status_code == 200
    except Exception:
        return False
