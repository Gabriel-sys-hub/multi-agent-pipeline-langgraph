"""Estado compartilhado do pipeline.

No LangGraph, os agentes não se chamam diretamente: cada nó lê o estado,
faz o seu trabalho e devolve só os campos que alterou. O grafo mescla
essas atualizações no estado e passa o resultado para o próximo nó.
"""

from __future__ import annotations

from typing import TypedDict


class Source(TypedDict):
    """Uma fonte coletada pelo browser agent."""

    title: str
    url: str
    snippet: str
    content: str


class PipelineState(TypedDict, total=False):
    topic: str  # tema pedido pelo usuário
    questions: list[str]  # subperguntas geradas pelo planejador
    sources: list[Source]  # fontes coletadas pelo browser agent
    analysis: str  # síntese do analista
    draft: str  # relatório do redator
    review: str  # parecer do revisor
    approved: bool  # decisão do revisor (controla a aresta condicional)
    revisions: int  # quantas revisões já aconteceram (trava o loop)
    log: list[str]  # trilha legível do que cada agente fez
