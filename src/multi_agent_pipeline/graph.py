"""O grafo do LangGraph: quem chama quem, e quando volta atrás.

    START → planejador → pesquisador → analista → redator → revisor ─┬→ END
                                                   ↑                 │
                                                   └── revisar ──────┘
                                              (aresta condicional, com
                                               teto de revisões)

A aresta condicional é o coração do LangGraph aqui: depois do revisor,
uma função olha o estado e decide o próximo nó. Sem isso seria só uma
fila de chamadas; com isso, o pipeline se autocorrige.
"""

from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from .agents import (
    BrowserAgent,
    make_analyst,
    make_planner,
    make_researcher,
    make_reviewer,
    make_writer,
)
from .browser_agent import get_browser_agent
from .config import settings
from .llm import get_llm
from .state import PipelineState


def route_after_review(state: PipelineState) -> str:
    """Decide o próximo passo depois do revisor."""
    if state.get("approved"):
        return END
    if state.get("revisions", 0) >= settings.max_revisions:
        # Teto de revisões: melhor entregar o que tem do que girar para sempre.
        return END
    return "writer"


def build_graph(
    llm: BaseChatModel | None = None,
    browser: BrowserAgent | None = None,
) -> CompiledStateGraph:
    llm = llm or get_llm()
    browser = browser or get_browser_agent()

    graph = StateGraph(PipelineState)
    graph.add_node("planner", make_planner(llm))
    graph.add_node("researcher", make_researcher(browser))
    graph.add_node("analyst", make_analyst(llm))
    graph.add_node("writer", make_writer(llm))
    graph.add_node("reviewer", make_reviewer(llm))

    graph.add_edge(START, "planner")
    graph.add_edge("planner", "researcher")
    graph.add_edge("researcher", "analyst")
    graph.add_edge("analyst", "writer")
    graph.add_edge("writer", "reviewer")
    # O desvio: aprovado (ou teto de revisões) encerra; senão volta ao redator.
    graph.add_conditional_edges("reviewer", route_after_review, ["writer", END])

    return graph.compile()


def run_pipeline(topic: str, **kwargs) -> PipelineState:
    graph = build_graph(**kwargs)
    return graph.invoke(
        {"topic": topic, "revisions": 0, "approved": False, "log": []}
    )
