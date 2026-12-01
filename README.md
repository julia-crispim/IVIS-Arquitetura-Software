# IVIS-Arquitetura-Software

Trabalho Final de Padrões e Arquitetura de Software — PUC-Campinas — Grupo 09

O **IVIS** (Inspeção Visual Inteligente) é um protótipo de inspeção de embalagens de
medicamento em linha de produção. O operador envia um vídeo da esteira; o sistema
detecta cada embalagem (YOLO + ByteTrack), lê lote, fabricação e validade (EasyOCR),
compara com o gabarito do processo e permite que o operador confirme ou corrija o
resultado.

## Tecnologias

| Camada | Tecnologia |
|---|---|
| Frontend | React + Vite |
| Backend | Python 3.12, Flask |
| Visão computacional | Ultralytics YOLO (`backend/models/best_v3.pt`), ByteTrack, OpenCV |
| OCR | EasyOCR |
| Banco de dados | SQLite |
| Qualidade | Ruff, ESLint, Prettier, pytest, GitHub Actions |

## Estrutura

```
backend/        API Flask, detecção, OCR, gabarito, repositório, observabilidade
src/            Frontend React
tests/          Testes do backend (pytest)
docs/           Documentação de arquitetura (capítulos 1 a 8)
diagrams/       Diagramas C4 (Mermaid)
adrs/           Registros de decisões de arquitetura
.github/        Workflow de integração contínua
```

## Como executar

Backend (porta 5000):

```bash
cd backend
pip install -r requirements.txt
python app.py
```

Frontend:

```bash
npm install
npm run dev
```

Variáveis de ambiente opcionais:

| Variável | Padrão | Uso |
|---|---|---|
| `IVIS_DB_PATH` | `backend/ivis.db` | Caminho do banco SQLite |
| `IVIS_LOG_LEVEL` | `INFO` | Nível do log |

## Qualidade e testes

```bash
pip install -r backend/requirements-dev.txt
python -m pytest -q tests
python -m ruff check backend tests
python -m ruff format --check backend tests
npx eslint src --max-warnings 0
npx prettier --check src
```

Os testes usam um banco temporário e não precisam do YOLO nem do EasyOCR. Os mesmos
passos rodam no GitHub Actions em todo Pull Request para a `main`.

## Documentação

1. [Contexto do sistema](docs/1-contexto.md)
2. [Atributos de qualidade](docs/2-qualidade.md)
3. [Arquitetura](docs/3-arquitetura.md) — diagramas C4 em [`diagrams/`](diagrams)
4. [Princípios SOLID](docs/4-solid.md)
5. [Clean Code](docs/5-clean-code.md)
6. [Padrões de projeto (GoF)](docs/6-gof.md)
7. [Aspectos transversais](docs/7-transversal.md)
8. [Conclusão](docs/8-conclusao.md)

## Decisões de arquitetura (ADRs)

| Nº | Decisão |
|---|---|
| [0001](adrs/0001-registro-de-decisoes.md) | Registrar as decisões em ADRs |
| [0002](adrs/0002-qualidade-automatizada-e-ci.md) | Ferramentas de qualidade e integração contínua |
| [0003](adrs/0003-camadas-do-backend-e-repositorio.md) | Camadas do backend e acesso a dados por repositório |
| [0004](adrs/0004-observabilidade-e-tratamento-de-erros.md) | Observabilidade e tratamento de erros |
| [0005](adrs/0005-padroes-de-projeto.md) | Padrões de projeto: Strategy, Adapter e Facade |

## Referência

Padrões de projeto: Refactoring Guru — <https://refactoring.guru/pt-br/design-patterns>
