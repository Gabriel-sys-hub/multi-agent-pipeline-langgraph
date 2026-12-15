# Pipeline multi-agente com LangGraph

Esse projeto nasceu de uma dúvida simples: em vez de jogar tudo num prompt
gigante e torcer, o que acontece se eu dividir o trabalho entre agentes
menores, cada um com uma função só? Foi o que eu fiz aqui. Você passa um
tema, e o pipeline pesquisa na web, lê as fontes, escreve um relatório em
Markdown e ainda passa o texto por um revisor, que pode mandar de volta
para correção.

Quem organiza essa conversa toda é o
[LangGraph](https://langchain-ai.github.io/langgraph/). Um dos agentes é um
browser agent, ou seja, ele navega na web de verdade: busca as páginas,
abre cada uma e extrai o texto que os outros agentes vão usar.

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

Cada agente é um nó do grafo. Eles não se chamam diretamente: todos leem e
escrevem num estado compartilhado, que fica no `state.py`. Um nó recebe o
estado, faz a parte dele e devolve só os campos que mudou. O LangGraph
mescla essa atualização e passa o estado adiante.

| Agente | O que ele faz | Usa LLM? |
| --- | --- | --- |
| Planejador | Quebra o tema em 3 subperguntas objetivas | Sim |
| Pesquisador (browser agent) | Busca cada subpergunta na web, abre as páginas e extrai o texto das fontes | Não, ele navega |
| Analista | Sintetiza as fontes respondendo às subperguntas, citando `[1]`, `[2]`... e apontando onde as fontes divergem | Sim |
| Redator | Transforma a análise num relatório em Markdown, com as fontes e as URLs no final | Sim |
| Revisor | Lê o relatório e responde `APROVADO` ou `REVISAR`, dizendo o que falta | Sim |

A parte que eu acho mais legal é o que acontece depois do revisor. No
`graph.py` tem uma função chamada `route_after_review`: ela olha o estado
e decide para onde o fluxo vai. Se o revisor pediu revisão, o texto volta
para o redator, que recebe o parecer junto com a versão anterior e corrige.
Para isso não virar um loop infinito, existe um teto de revisões
(`MAX_REVISIONS`, padrão 2). Sem esse desvio, o projeto seria só uma fila
de chamadas; com ele, o pipeline consegue se corrigir sozinho.

## O browser agent

Ele funciona em dois modos, e os dois seguem o mesmo contrato:
`search(query) -> list[Source]`.

- **`light`** (o padrão): busca no DuckDuckGo com `requests` e extrai o
  texto das páginas com BeautifulSoup. É leve e não baixa navegador
  nenhum. O limite dele é não executar JavaScript, então site que monta o
  conteúdo no cliente pode voltar vazio. Nesse caso, eu uso o snippet que
  veio na busca mesmo.
- **`playwright`**: abre um Chromium de verdade, em modo headless, espera
  a página renderizar e extrai o texto. É mais fiel, mas exige instalar o
  Playwright e o navegador.

Se uma busca falhar no meio do caminho (rede, bloqueio, timeout), o
pesquisador registra a falha e o pipeline segue com as fontes que
conseguiu pegar. Um agente fora do ar não derruba o fluxo inteiro.

## Como rodar

Você vai precisar de Python 3.11+ e, no modo padrão, do
[Ollama](https://ollama.com) rodando na sua máquina com o modelo baixado
(`ollama pull llama3.1`). Não precisa de chave paga nenhuma.

No Windows, pelo PowerShell:

```powershell
git clone https://github.com/Gabriel-sys-hub/multi-agent-pipeline-langgraph.git
cd multi-agent-pipeline-langgraph
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m multi_agent_pipeline "como funciona RAG com pgvector"
```

O modo recomendado instala o projeto em edição e já inclui o `pytest`
declarado no extra `dev` do `pyproject.toml`. Como alternativa, você pode
usar `pip install -r requirements.txt`, mas esse arquivo não instala os
extras opcionais.

O relatório sai em `relatorio.md`, e o terminal vai mostrando o que cada
agente fez. Se quiser ver uma saída antes de rodar, deixei um exemplo em
[`examples/exemplo-execucao.md`](examples/exemplo-execucao.md).

Outras formas de rodar:

```powershell
# Sem LLM nenhum, só para ver o grafo girando (respostas fixas)
python -m multi_agent_pipeline "tema qualquer" --provider mock

# Com o browser agent de verdade (Chromium via Playwright)
pip install -e ".[playwright]"
playwright install chromium
python -m multi_agent_pipeline "tema qualquer" --browser playwright

# Com OpenAI
pip install -e ".[openai]"
$env:OPENAI_API_KEY = "sua-chave"
python -m multi_agent_pipeline "tema qualquer" --provider openai
```

## Configuração

Tudo por variável de ambiente. É só copiar o `.env.example` para `.env` e
ajustar o que quiser; os padrões já funcionam com o Ollama local.

| Variável | Padrão | Para quê |
| --- | --- | --- |
| `LLM_PROVIDER` | `ollama` | `ollama`, `openai` ou `mock` |
| `OLLAMA_MODEL` | `llama3.1` | Modelo local |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | URL da API local do Ollama |
| `OPENAI_MODEL` | `gpt-4o-mini` | Só se usar `openai` (a chave vai em `OPENAI_API_KEY`, no ambiente) |
| `BROWSER_MODE` | `light` | `light` ou `playwright` |
| `MAX_SOURCES` | `5` | Fontes por subpergunta |
| `MAX_REVISIONS` | `2` | Teto do loop revisor → redator |

## Estrutura

```text
src/multi_agent_pipeline/
├── state.py          # o estado compartilhado entre os agentes
├── agents.py         # planejador, pesquisador, analista, redator, revisor
├── browser_agent.py  # o agente que navega (light e playwright)
├── graph.py          # nós, arestas e o desvio depois do revisor
├── llm.py            # Ollama / OpenAI / mock
├── config.py         # configuração via .env
└── cli.py            # linha de comando
tests/                # testes do grafo com LLM e browser falsos
examples/             # saída de uma execução
```

## Testes

```powershell
pip install -e ".[dev]"
python -m pytest
```

Os testes rodam o grafo inteiro com um LLM falso e um browser falso, sem
rede e sem modelo. Eles cobrem o caminho em que o revisor aprova de
primeira, o loop de revisão e o teto que encerra esse loop.

## Limitações que eu já conheço

- O modo `light` não executa JavaScript. Para site pesado, o modo
  `playwright` resolve, mas é mais lento.
- A qualidade do relatório depende do modelo local. O `llama3.1` dá conta
  do fluxo, mas um modelo maior escreve e revisa melhor.
- A busca usa o HTML do DuckDuckGo, que pode mudar ou bloquear robô. O
  pipeline segue com menos fontes quando isso acontece, mas sem fonte
  nenhuma ele não faz milagre.
- É um projeto de estudo: não tem fila, não guarda o estado entre uma
  execução e outra e não tem interface. O foco aqui é o desenho
  multi-agente mesmo.

## Licença

MIT, veja o arquivo [LICENSE](LICENSE).
