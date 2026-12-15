# Exemplo de execução

Saída real de uma rodada em modo `mock` (sem LLM, só para validar o grafo
de ponta a ponta). Nesse ambiente de teste o DuckDuckGo não respondeu, então
o browser agent registrou as falhas e o pipeline seguiu com o que tinha —
é o comportamento esperado: busca fora do ar não derruba o fluxo. Rodando
no meu notebook, com o Ollama ligado, as buscas retornam as fontes e o
relatório sai completo, com citações.

```text
$ python -m multi_agent_pipeline "o que é LangGraph e para que serve" --provider mock
Tema: o que é LangGraph e para que serve
Rodando o pipeline...
  - planejador: 3 subperguntas
  - browser agent: 0 fontes coletadas (3 busca(s) falharam)
  - analista: síntese pronta
  - redator: relatório escrito
  - revisor: aprovou

Relatório (aprovado pelo revisor) salvo em relatorio.md
Fontes coletadas: 0
```

Com o Ollama (modo padrão), o comando é o mesmo, sem `--provider mock`:

```powershell
python -m multi_agent_pipeline "como funciona RAG com pgvector"
```
