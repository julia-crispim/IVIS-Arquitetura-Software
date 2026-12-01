# ADR 0001 — Registrar as decisões de arquitetura em ADRs

**Status:** Aceito

## Contexto

O trabalho mudou a estrutura do IVIS em vários Pull Requests (ferramentas de
qualidade, padrões de projeto, observabilidade, refatoração). Sem um registro, o
motivo de cada decisão fica só na memória do grupo ou espalhado nas descrições dos
PRs, e quem chega depois não sabe o que foi considerado e descartado.

## Decisão

Cada decisão de arquitetura relevante é registrada em um arquivo Markdown curto na
pasta `adrs/`, numerado em sequência (`0001`, `0002`, ...), com as seções:
**Status**, **Contexto**, **Decisão**, **Alternativas consideradas** e
**Consequências**.

- Um ADR aceito não é reescrito. Se a decisão mudar, um novo ADR a substitui e o
  antigo passa a "Substituído por ADR XXXX".
- A descrição de cada Pull Request indica o ADR relacionado.
- Os capítulos de `docs/` apontam para os ADRs, e os ADRs apontam para o código.

## Alternativas consideradas

- **Só a descrição dos Pull Requests:** fica dispersa e não mostra as alternativas.
- **Um documento único de arquitetura:** mistura descrição do sistema com histórico
  de decisões e tende a ficar desatualizado.

## Consequências

- O motivo de cada decisão fica versionado junto com o código.
- Custo pequeno: um arquivo por decisão, revisado no mesmo Pull Request.

## ADRs

| Nº | Decisão |
|---|---|
| [0001](0001-registro-de-decisoes.md) | Registrar as decisões em ADRs |
| [0002](0002-qualidade-automatizada-e-ci.md) | Ferramentas de qualidade e integração contínua |
| [0003](0003-camadas-do-backend-e-repositorio.md) | Camadas do backend e acesso a dados por repositório |
| [0004](0004-observabilidade-e-tratamento-de-erros.md) | Observabilidade e tratamento de erros |
| [0005](0005-padroes-de-projeto.md) | Padrões de projeto: Strategy, Adapter e Facade |
