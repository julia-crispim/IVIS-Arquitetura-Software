# ADR 0003 — Camadas do backend e acesso a dados por repositório

**Status:** Aceito

## Contexto

O backend Flask concentrava em `app.py` as rotas HTTP, o fluxo da inspeção de
vídeo e o SQL. As rotas abriam e fechavam a conexão à mão (15 chamadas de
`get_connection()` e 20 `connection.close()` em `app.py`) e o SQL que grava a
correção do operador estava repetido em duas rotas. Isso dificultava os testes e
deixava conexões abertas em caso de erro.

## Decisão

Organizar o backend como um monólito modular em camadas, sem mudar a API nem o
banco:

| Camada | Módulos |
|---|---|
| Rotas (HTTP) | `app.py` |
| Serviço / regra de negócio | `servico_inspecao.py` (Facade), `gabarito.py` |
| Integração (visão e OCR) | `yolo_detector.py`, `ocr_processor.py` |
| Dados | `repositorio.py` (`RepositorioInspecoes`), `database.py` |
| Utilitários compartilhados | `texto.py`, `imagens.py`, `observabilidade.py` |

- As rotas de inspeções e feedbacks usam `RepositorioInspecoes`; a conexão é aberta
  e fechada por um gerenciador de contexto.
- As dependências (conexão, detector, leitor de OCR) podem ser passadas no
  construtor, o que permite testar sem YOLO, sem EasyOCR e com banco temporário.
- O caminho do banco pode ser trocado pela variável `IVIS_DB_PATH`.

## Alternativas consideradas

- **Separar em microsserviços:** sem ganho para um protótipo que roda numa única
  estação; acrescentaria rede, implantação e falhas parciais.
- **Usar um ORM (SQLAlchemy):** mudaria todo o acesso a dados de uma vez; o
  repositório com SQL parametrizado resolve o problema com menos risco.

## Consequências

- `app.py` passou de 849 para 664 linhas e de 15 para 8 chamadas de
  `get_connection()`; os testes passaram de 51 para 60 (PR 10).
- O comportamento foi preservado: 6 testes de caracterização escritos antes da
  mudança continuaram passando sem alteração.
- Limitação: as rotas de processos, gabarito e importação de imagens ainda têm SQL
  em `app.py`, e todas as rotas continuam num único arquivo.

Detalhes: [docs/3-arquitetura.md](../docs/3-arquitetura.md),
[docs/4-solid.md](../docs/4-solid.md) e [docs/5-clean-code.md](../docs/5-clean-code.md).
