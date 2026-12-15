"""Os agentes do pipeline. Cada um é um nó do grafo.

Um nó é só uma função ``estado -> atualização parcial do estado``.
Quem decide a ordem (e os desvios) é o grafo, em ``graph.py``.
"""

from __future__ import annotations

import re
from typing import Protocol

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from .browser_agent import summarize_sources
from .state import PipelineState, Source


class BrowserAgent(Protocol):
    def search(self, query: str, max_results: int | None = None) -> list[Source]: ...


def _ask(llm: BaseChatModel, system: str, user: str) -> str:
    response = llm.invoke([SystemMessage(content=system), HumanMessage(content=user)])
    return str(response.content).strip()


def _log(state: PipelineState, message: str) -> list[str]:
    return [*state.get("log", []), message]


# ---------------------------------------------------------------- planejador
def make_planner(llm: BaseChatModel):
    def planner(state: PipelineState) -> dict:
        text = _ask(
            llm,
            "Você é um planejador de pesquisa. Responda só com a lista numerada, "
            "sem introdução nem conclusão.",
            f"Tema: {state['topic']}\n\n"
            "Quebre o tema em 3 subperguntas objetivas que, respondidas, "
            "cobrem o assunto. Uma por linha, numeradas.",
        )
        questions = [
            re.sub(r"^\d+[.)]\s*", "", line).strip()
            for line in text.splitlines()
            if line.strip()
        ][:3] or [state["topic"]]
        return {
            "questions": questions,
            "log": _log(state, f"planejador: {len(questions)} subperguntas"),
        }

    return planner


# --------------------------------------------------------------- pesquisador
def make_researcher(browser: BrowserAgent):
    """O pesquisador é o browser agent: ele não usa LLM, ele navega."""

    def researcher(state: PipelineState) -> dict:
        sources: list[Source] = []
        seen: set[str] = set()
        failures = 0
        for question in state["questions"]:
            try:
                results = browser.search(question)
            except Exception:
                # Busca fora do ar não pode derrubar o pipeline inteiro:
                # o analista trabalha com o que conseguiu coletar.
                failures += 1
                continue
            for source in results:
                if source["url"] and source["url"] not in seen:
                    seen.add(source["url"])
                    sources.append(source)
        note = f"browser agent: {len(sources)} fontes coletadas"
        if failures:
            note += f" ({failures} busca(s) falharam)"
        return {"sources": sources, "log": _log(state, note)}

    return researcher


# ------------------------------------------------------------------ analista
def make_analyst(llm: BaseChatModel):
    def analyst(state: PipelineState) -> dict:
        analysis = _ask(
            llm,
            "Você é um analista. Use SOMENTE as fontes fornecidas, cite-as "
            "como [1], [2]... e sinalize divergências entre elas. Não invente dados.",
            f"Tema: {state['topic']}\n"
            f"Subperguntas: {'; '.join(state['questions'])}\n\n"
            f"Fontes:\n{summarize_sources(state['sources'])}\n\n"
            "Escreva uma síntese estruturada respondendo às subperguntas.",
        )
        return {"analysis": analysis, "log": _log(state, "analista: síntese pronta")}

    return analyst


# ------------------------------------------------------------------- redator
def make_writer(llm: BaseChatModel):
    def writer(state: PipelineState) -> dict:
        revision_note = ""
        if state.get("review") and not state.get("approved"):
            revision_note = (
                "\n\nEsta é uma REVISÃO. Corrija o texto anterior atendendo ao "
                f"parecer do revisor:\n{state['review']}\n\n"
                f"Texto anterior:\n{state.get('draft', '')}"
            )
        draft = _ask(
            llm,
            "Você é um redator técnico. Escreva em português brasileiro, "
            "claro e direto, em Markdown.",
            f"Tema: {state['topic']}\n\n"
            f"Análise do analista:\n{state['analysis']}\n\n"
            "Escreva um relatório curto com: título, introdução de 2-3 frases, "
            "seções respondendo às subperguntas com citações [n], conclusão e "
            "lista de fontes com URLs."
            f"{revision_note}",
        )
        return {"draft": draft, "log": _log(state, "redator: relatório escrito")}

    return writer


# ------------------------------------------------------------------- revisor
def make_reviewer(llm: BaseChatModel):
    def reviewer(state: PipelineState) -> dict:
        review = _ask(
            llm,
            "Você é um revisor rigoroso. Comece a resposta com APROVADO ou "
            "REVISAR, e depois justifique em até 5 linhas.",
            f"Tema: {state['topic']}\n\nRelatório:\n{state['draft']}\n\n"
            "O relatório responde ao tema, cita as fontes e não inventa dados? "
            "Se faltar algo importante, peça REVISAR dizendo exatamente o quê.",
        )
        approved = review.upper().startswith("APROVADO")
        return {
            "review": review,
            "approved": approved,
            "revisions": state.get("revisions", 0) + (0 if approved else 1),
            "log": _log(
                state,
                f"revisor: {'aprovou' if approved else 'pediu revisão'}",
            ),
        }

    return reviewer
