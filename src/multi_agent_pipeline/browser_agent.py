"""Browser agent: o agente que sai do grafo e navega na web de verdade.

Dois modos:
- ``light`` (padrão): busca no DuckDuckGo (HTML) com ``requests`` e extrai
  o texto das páginas com BeautifulSoup. Leve, sem baixar navegador.
  Limite: não executa JavaScript, então sites que montam o conteúdo no
  cliente podem voltar vazios.
- ``playwright``: abre um Chromium de verdade (headless), espera a página
  renderizar e extrai o texto. Mais fiel, mas exige
  ``pip install playwright`` + ``playwright install chromium``.

Nos dois modos o contrato é o mesmo: ``search(query) -> list[Source]``.
É isso que permite trocar a implementação sem tocar nos outros agentes.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlparse

import requests
from bs4 import BeautifulSoup

from .config import settings
from .state import Source

_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; multi-agent-pipeline/0.1)"}
_MAX_CONTENT_CHARS = 4000


def _clean_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)[:_MAX_CONTENT_CHARS]


def _unwrap_ddg_url(href: str) -> str:
    """O DuckDuckGo embrulha os links em /l/?uddg=<url codificada>."""
    parsed = urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        return unquote(target)
    return href


class LightBrowserAgent:
    """Busca + leitura de páginas com requests/BeautifulSoup."""

    def search(self, query: str, max_results: int | None = None) -> list[Source]:
        max_results = max_results or settings.max_sources
        response = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
            headers=_HEADERS,
            timeout=10,
        )
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        sources: list[Source] = []
        for result in soup.select(".result")[:max_results]:
            link = result.select_one(".result__a")
            if link is None:
                continue
            url = _unwrap_ddg_url(link.get("href", ""))
            snippet_el = result.select_one(".result__snippet")
            sources.append(
                Source(
                    title=link.get_text(strip=True),
                    url=url,
                    snippet=snippet_el.get_text(strip=True) if snippet_el else "",
                    content=self._fetch(url),
                )
            )
        return sources

    def _fetch(self, url: str) -> str:
        try:
            response = requests.get(url, headers=_HEADERS, timeout=10)
            response.raise_for_status()
            return _clean_text(response.text)
        except requests.RequestException:
            # Página fora do ar ou bloqueando robôs: seguimos com o snippet.
            return ""


class PlaywrightBrowserAgent:
    """Mesmo contrato, mas com Chromium de verdade (executa JavaScript)."""

    def search(self, query: str, max_results: int | None = None) -> list[Source]:
        from playwright.sync_api import sync_playwright  # import tardio: é opcional

        max_results = max_results or settings.max_sources
        sources: list[Source] = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(user_agent=_HEADERS["User-Agent"])
            page.goto(f"https://html.duckduckgo.com/html/?q={query}", timeout=30_000)
            links = page.eval_on_selector_all(
                ".result__a",
                "els => els.map(e => ({title: e.textContent.trim(), href: e.href}))",
            )
            for item in links[:max_results]:
                url = _unwrap_ddg_url(item["href"])
                content = ""
                try:
                    page.goto(url, timeout=30_000)
                    page.wait_for_timeout(1_000)
                    content = _clean_text(page.content())
                except Exception:
                    content = ""
                sources.append(
                    Source(title=item["title"], url=url, snippet="", content=content)
                )
            browser.close()
        return sources


def get_browser_agent(mode: str | None = None) -> LightBrowserAgent | PlaywrightBrowserAgent:
    mode = (mode or settings.browser_mode).lower()
    if mode == "light":
        return LightBrowserAgent()
    if mode == "playwright":
        return PlaywrightBrowserAgent()
    raise ValueError(f"BROWSER_MODE desconhecido: {mode!r} (use light ou playwright)")


def summarize_sources(sources: list[Source]) -> str:
    """Monta o bloco de fontes que vai para o prompt do analista/redator."""
    blocks = []
    for i, source in enumerate(sources, start=1):
        body = source["content"] or source["snippet"] or "(sem texto extraído)"
        body = re.sub(r"\n{3,}", "\n\n", body)
        blocks.append(f"[{i}] {source['title']}\nURL: {source['url']}\n{body}")
    return "\n\n---\n\n".join(blocks)
