"""Fábrica de LLM: Ollama local por padrão, OpenAI opcional, mock p/ testes."""

from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from .config import settings


def get_llm(provider: str | None = None) -> BaseChatModel:
    provider = (provider or settings.llm_provider).lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=0.3,
        )

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=settings.openai_model, temperature=0.3)

    if provider == "mock":
        # Respostas fixas para rodar o grafo inteiro sem nenhum modelo.
        # A ordem segue os nós: planejador, analista, redator, revisor.
        return FakeListChatModel(
            responses=[
                "1. O que é o tema?\n2. Quais os principais pontos?\n3. Quais os desafios?",
                "Síntese (mock): os pontos centrais aparecem nas fontes coletadas.",
                "# Relatório (mock)\n\nTexto gerado no modo mock, sem LLM real.",
                "APROVADO. O relatório cobre o tema e cita as fontes.",
            ]
        )

    raise ValueError(f"LLM_PROVIDER desconhecido: {provider!r} (use ollama, openai ou mock)")
