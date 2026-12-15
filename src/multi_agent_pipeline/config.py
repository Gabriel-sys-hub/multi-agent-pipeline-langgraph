"""Configuração via variáveis de ambiente (.env)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    # ollama (padrão, local e grátis) | openai | mock (sem LLM, p/ testes)
    llm_provider: str = os.getenv("LLM_PROVIDER", "ollama")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.1")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    # light = requests + BeautifulSoup | playwright = navegador de verdade
    browser_mode: str = os.getenv("BROWSER_MODE", "light")
    max_sources: int = int(os.getenv("MAX_SOURCES", "5"))
    max_revisions: int = int(os.getenv("MAX_REVISIONS", "2"))


settings = Settings()
