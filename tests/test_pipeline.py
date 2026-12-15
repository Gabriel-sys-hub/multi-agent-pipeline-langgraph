"""Testes do grafo inteiro com LLM falso e browser falso (sem rede)."""

from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langgraph.graph import END

from multi_agent_pipeline.browser_agent import _clean_text, _unwrap_ddg_url
from multi_agent_pipeline.graph import route_after_review, run_pipeline
from multi_agent_pipeline.state import Source


class FakeBrowser:
    def search(self, query: str, max_results: int | None = None) -> list[Source]:
        return [
            Source(
                title=f"Fonte sobre {query}",
                url=f"https://example.com/{abs(hash(query)) % 9999}",
                snippet="resumo",
                content="conteúdo da página",
            )
        ]


def fake_llm(review: str) -> FakeListChatModel:
    return FakeListChatModel(
        responses=[
            "1. Pergunta um?\n2. Pergunta dois?\n3. Pergunta três?",
            "síntese da análise",
            "# Relatório\n\ntexto final",
            review,
            # respostas extras caso haja revisão (redator + revisor de novo)
            "# Relatório revisado\n\ntexto corrigido",
            "APROVADO. Agora sim.",
        ]
    )


def test_pipeline_aprovado_de_primeira():
    state = run_pipeline(
        "tema de teste", llm=fake_llm("APROVADO. Tudo certo."), browser=FakeBrowser()
    )
    assert state["approved"] is True
    assert state["revisions"] == 0
    assert len(state["questions"]) == 3
    assert len(state["sources"]) == 3  # uma por subpergunta, sem duplicar
    assert state["draft"].startswith("# Relatório")


def test_pipeline_revisa_e_depois_aprova():
    state = run_pipeline(
        "tema de teste",
        llm=fake_llm("REVISAR. Falta citar as fontes."),
        browser=FakeBrowser(),
    )
    assert state["approved"] is True
    assert state["revisions"] == 1
    assert "revisado" in state["draft"]


def test_rota_do_revisor_respeita_teto_de_revisoes():
    assert route_after_review({"approved": True, "revisions": 0}) == END
    assert route_after_review({"approved": False, "revisions": 0}) == "writer"
    assert route_after_review({"approved": False, "revisions": 99}) == END


def test_browser_extrai_texto_limpo():
    html = "<html><body><nav>menu</nav><p>Olá, mundo.</p><script>x()</script></body></html>"
    assert _clean_text(html) == "Olá, mundo."


def test_browser_desembrulha_link_do_duckduckgo():
    href = "//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fpagina&rut=abc"
    assert _unwrap_ddg_url(href) == "https://example.com/pagina"
