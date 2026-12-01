# ADR 0004 — Observabilidade e tratamento de erros

**Status:** Aceito

## Contexto

O backend não tinha logs: os erros eram devolvidos na resposta sem nenhum registro. Quando o
processamento de um vídeo (cerca de 1 minuto) falhava ou ficava lento, não havia
como saber em que etapa nem associar as mensagens à requisição.

## Decisão

- Um módulo `observabilidade.py`, ligado ao Flask por
  `configurar_observabilidade(app)`.
- **Request id:** cada requisição usa o cabeçalho `X-Request-ID` recebido ou gera um
  novo; o id volta na resposta e aparece em todas as linhas de log.
- **Logs:** `logging` da biblioteca padrão, formato
  `data nível [request_id] ivis: mensagem`, nível pela variável `IVIS_LOG_LEVEL`.
  Cada requisição registra método, caminho, status e duração.
- **Tempo por etapa:** `medir("...")` registra a duração da detecção e do OCR.
- **Métricas e saúde:** contadores em memória por faixa de status e
  `GET /api/health`, que testa o banco e responde 200 ou 503.
- **Erros:** a regra de negócio lança exceções com nome do domínio
  (`VideoJaProcessado`, `NenhumaEmbalagemEncontrada`); só a rota as traduz em HTTP
  (409 e 422). Erros inesperados são registrados com `logger.exception` e devolvem
  500. Nenhum `except` fica sem registro.
- A gravação de um processo é uma única transação, com `rollback` em caso de erro.

## Alternativas consideradas

- **OpenTelemetry / Prometheus:** exigem coletor e servidor externos; excessivo para
  um protótipo local.
- **Logs em JSON:** úteis com ferramentas de agregação, que o projeto não usa;
  o texto é mais fácil de ler no terminal.

## Consequências

- Uma falha pode ser seguida pelo request id, e o tempo de cada etapa aparece no
  log.
- Os contadores são zerados quando o backend reinicia.
- Sem exportação para ferramentas externas.

Detalhes: [docs/7-transversal.md](../docs/7-transversal.md).
