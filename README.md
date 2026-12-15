# Pipeline Multi-Agente com LangGraph + Browser Agent

Eu montei esse projeto para estudar, na prática, como vários agentes de IA
trabalham juntos num fluxo só — em vez de um prompt gigante tentando fazer
tudo. Você passa um tema, e o pipeline pesquisa na web, analisa as fontes,
escreve um relatório em Markdown e ainda passa por um revisor que pode
mandar o texto de volta para correção.

A orquestração é feita com [LangGraph](https://langchain-ai.github.io/langgraph/),
e um dos agentes é um **browser agent**: ele navega na web de verdade,
busca as páginas e extrai o texto que os outros agentes vão usar.

## Como funciona

```mermaid
flowchart LR
    START([tema]) --> planner[Planejador]
    planner --> researcher[Pesquisador<br/>browser agent]
    researcher --> analyst[Analista]
    analyst --> writer[Redator]
    writer --> reviewer[Revisor]
    reviewer -->|aprovado ou teto de revisões| END([relatório .md])
    reviewer -->|revisar| writer
```

Cada agente é um **nó** do grafo. Eles não se chamam diretamente: todos leem
e escrevem num **estado compartilhado** (`state.py`). Um nó recebe o estado,
faz o trabalho dele e devolve só os campos que mudou; o LangGraph mescla
essa atualização e passa o estado adiante.

| Agente | O que faz | Usa LLM? |
| --- | --- | --- |
| **Planejador** | Quebra o tema em 3 subperguntas objetivas | Sim |
| **Pesquisador** (browser agent) | Busca cada subpergunta na web, abre as páginas e extrai o texto das fontes | Não — ele navega |
| **Analista** | Sintetiza as fontes respondendo às subperguntas, citando `[1]`, `[2]`... e sinalizando divergências | Sim |
| **Redator** | Transforma a análise num relatório em Markdown, com fontes e URLs | Sim |
| **Revisor** | Julga o relatório: responde `APROVADO` ou `REVISAR` dizendo o que falta | Sim |

O ponto mais interessante é a **aresta condicional** depois do revisor
(`route_after_review`, em `graph.py`): uma função olha o estado e decide o
próximo nó. Se o revisor pediu revisão, o fluxo volta para o redator — que
recebe o parecer e o texto anterior para corrigir. Um teto de revisões
(`MAX_REVISIONS`, padrão 2) garante que o loop sempre termina.

## O browser agent

Ele tem dois modos, com o mesmo contrato (`search(query) -> list[Source]`):

- **`light`** (padrão): busca no DuckDuckGo com `requests` e extrai o texto
  das páginas com BeautifulSoup. Leve, não baixa navegador nenhum. O limite
  é não executar JavaScript — site que monta o conteúdo no cliente pode
  voltar vazio, e aí eu uso o snippet da busca.
- **`playwright`**: abre um Chromium de verdade (headless), espera a página
  renderizar e extrai o texto. Mais fiel, em troca de instalar o Playwright
  e o navegador.

Se uma busca falhar (rede, bloqueio, timeout), o pesquisador registra a
falha e o pipeline segue com as fontes que conseguiu — um agente fora do ar
não derruba o fluxo inteiro.

## Como rodar

Pré-requisitos: Python 3.11+ e, para o modo padrão, o
[Ollama](https://ollama.com) rodando localmente com o modelo baixado
(`ollama pull llama3.1`). Sem chave paga nenhuma.

No Windows (PowerShell):

```powershell
git clone https://github.com/Gabriel-sys-hub/multi-agent-pipeline-langgraph.git
cd multi-agent-pipeline-langgraph
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PYTHONPATH = "src"
python -m multi_agent_pipeline "como funciona RAG com pgvector"
```

O relatório sai em `relatorio.md`, e o terminal mostra a trilha de cada
agente. Uma saída de exemplo está em
[`examples/exemplo-execucao.md`](examples/exemplo-execucao.md).

Outras formas de rodar:

```powershell
# Sem LLM nenhum, só para ver o grafo girando (respostas fixas)
python -m multi_agent_pipeline "tema qualquer" --provider mock

# Com o browser agent de verdade (Chromium via Playwright)
pip install playwright
playwright install chromium
python -m multi_agent_pipeline "tema qualquer" --browser playwright
```

## Configuração

Tudo por variável de ambiente — copie `.env.example` para `.env` e ajuste.
Os padrões já funcionam com o Ollama local:

| Variável | Padrão | Para quê |
| --- | --- | --- |
| `LLM_PROVIDER` | `ollama` | `ollama`, `openai` ou `mock` |
| `OLLAMA_MODEL` | `llama3.1` | modelo local |
| `OPENAI_MODEL` | `gpt-4o-mini` | só se usar `openai` (a chave vai em `OPENAI_API_KEY`, no ambiente) |
| `BROWSER_MODE` | `light` | `light` ou `playwright` |
| `MAX_SOURCES` | `5` | fontes por subpergunta |
| `MAX_REVISIONS` | `2` | teto do loop revisor → redator |

## Estrutura

```text
src/multi_agent_pipeline/
├── state.py          # o estado compartilhado entre os agentes
├── agents.py         # planejador, pesquisador, analista, redator, revisor
├── browser_agent.py  # o agente que navega (light e playwright)
├── graph.py          # nós, arestas e a aresta condicional do revisor
├── llm.py            # Ollama / OpenAI / mock
├── config.py         # configuração via .env
└── cli.py            # linha de comando
tests/                # testes do grafo com LLM e browser falsos
examples/             # saída de uma execução real
```

## Testes

```powershell
pip install pytest
python -m pytest
```

Os testes rodam o grafo inteiro com um LLM falso e um browser falso — sem
rede e sem modelo — cobrindo o caminho aprovado de primeira, o loop de
revisão e o teto de revisões.

## Limitações que eu já conheço

- O modo `light` não executa JavaScript; para sites pesados, o modo
  `playwright` resolve, mas é mais lento.
- A qualidade do relatório depende do modelo local: o `llama3.1` dá conta
  do fluxo, mas um modelo maior escreve e revisa melhor.
- A busca usa o HTML do DuckDuckGo, que pode mudar ou bloquear robôs; o
  pipeline degrada com elegância (segue com menos fontes), mas não faz
  milagre sem fonte nenhuma.
- É um projeto de estudo: sem filas, sem persistência do estado entre
  execuções e sem interface — o foco é o desenho multi-agente.

## Licença

MIT — veja [LICENSE](LICENSE).
