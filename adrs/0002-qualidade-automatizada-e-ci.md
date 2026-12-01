# ADR 0002 — Ferramentas de qualidade e integração contínua

**Status:** Aceito

## Contexto

O código do IVIS (Python no backend, React no frontend) não tinha verificação
automática de estilo, erros ou testes. Problemas de formatação e imports não usados
apareciam nas revisões, e nada garantia que uma mudança não quebrasse o que já
funcionava.

## Decisão

- **Python:** Ruff para análise estática e formatação, configurado em
  `pyproject.toml` (regras `E4`, `E7`, `E9`, `F` e `I`; linhas de até 100
  caracteres). PR 03.
- **JavaScript:** ESLint (`eslint.config.mjs`) e Prettier (`.prettierrc.json`) em
  `src`. PR 04.
- **Testes:** pytest em `tests/`, com banco SQLite temporário (`IVIS_DB_PATH`) e sem
  YOLO nem EasyOCR (dependências trocadas por falsas). PR 10.
- **CI:** GitHub Actions (`.github/workflows/ci.yml`) em todo Pull Request e push
  para a `main`, com três jobs: Ruff, pytest e frontend (ESLint
  `--max-warnings 0`, Prettier `--check` e build). PRs 05 e 10.
- Os avisos encontrados são corrigidos no código; regras não são desativadas para
  esconder problemas.

## Alternativas consideradas

- **Flake8 + Black + isort:** três ferramentas no lugar de uma; o Ruff faz o mesmo
  papel, mais rápido e com uma só configuração.
- **Rodar os testes com YOLO e EasyOCR no CI:** instalaria o torch (vários GB) em
  cada execução. Os testes usam dependências falsas e o modelo real é validado à
  parte, com o vídeo da linha.

## Consequências

- Estilo e erros simples deixam de ser discutidos na revisão.
- Um Pull Request que quebra testes, lint ou build fica marcado no GitHub.
- O job de testes instala só `backend/requirements-dev.txt` (bibliotecas leves).
- Limitação: o CI não testa o modelo YOLO nem o EasyOCR reais.
