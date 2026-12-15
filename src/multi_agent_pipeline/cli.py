"""CLI: python -m multi_agent_pipeline "tema da pesquisa" """

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .browser_agent import get_browser_agent
from .graph import run_pipeline
from .llm import get_llm


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="multi-agent-pipeline",
        description="Pipeline multi-agente (LangGraph + browser agent) que "
        "pesquisa um tema na web e entrega um relatório em Markdown.",
    )
    parser.add_argument("topic", help="tema da pesquisa, entre aspas")
    parser.add_argument(
        "--provider",
        choices=["ollama", "openai", "mock"],
        help="provedor de LLM (padrão: o do .env, ollama)",
    )
    parser.add_argument(
        "--browser",
        choices=["light", "playwright"],
        help="modo do browser agent (padrão: o do .env, light)",
    )
    parser.add_argument(
        "--output",
        default="relatorio.md",
        help="arquivo do relatório final (padrão: relatorio.md)",
    )
    args = parser.parse_args(argv)

    print(f"Tema: {args.topic}\nRodando o pipeline...")
    state = run_pipeline(
        args.topic,
        llm=get_llm(args.provider) if args.provider else None,
        browser=get_browser_agent(args.browser) if args.browser else None,
    )

    for line in state.get("log", []):
        print(f"  - {line}")

    output = Path(args.output)
    output.write_text(state["draft"], encoding="utf-8")
    status = "aprovado pelo revisor" if state.get("approved") else "entregue sem aprovação final"
    print(f"\nRelatório ({status}) salvo em {output.resolve()}")
    print(f"Fontes coletadas: {len(state.get('sources', []))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
