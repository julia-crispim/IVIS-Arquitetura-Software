# 7. Aspectos transversais

Aspectos que atravessam todas as camadas: observabilidade, tratamento de erros,
transações, configuração e integração contínua. Os links usam `64359e0fdb8a84ba5e678528584e50a242f49a56`.

## 7.1 Observabilidade (PR 09)

Tudo fica em `backend/observabilidade.py`, ligado ao Flask por uma chamada:
`configurar_observabilidade(app)`.

### Request id

Cada requisição recebe um identificador. Se o cliente envia `X-Request-ID`, ele é
reaproveitado (até 64 caracteres); senão, é gerado. O id volta no cabeçalho da
resposta e aparece em todas as linhas de log da requisição.

```python
    @app.before_request
    def _inicio_requisicao():
        recebido = request.headers.get(CABECALHO_REQUEST_ID, "").strip()
        g.request_id = recebido[:64] if recebido else uuid4().hex
        g.inicio = time.perf_counter()
```

Evidência: [`observabilidade.py#L60-L90`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/observabilidade.py#L60-L90)
e o filtro que coloca o id em cada linha em
[`#L25-L30`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/observabilidade.py#L25-L30).

### Logs

Formato: `data nível [request_id] ivis: mensagem`. O nível vem da variável
`IVIS_LOG_LEVEL` (padrão `INFO`). Ao fim de cada requisição é registrada uma linha com
método, caminho, status e duração em milissegundos.

### Tempo por etapa

O gerenciador de contexto `medir` registra a duração de uma etapa. A Facade mede a
detecção e o OCR, as duas etapas mais lentas.

```python
        with medir("deteccao_rastreamento"):
            detected_packages = self._detectar(caminho_video)
```

Evidência: [`observabilidade.py#L93-L109`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/observabilidade.py#L93-L109)
e o uso em
[`servico_inspecao.py#L163-L164`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L163-L164)
e [`#L177`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L177).

### Métricas e health check

`Metricas` conta requisições por faixa de status (2xx, 4xx, 5xx), erros de servidor
e tempo no ar. Os contadores ficam em memória e são zerados quando o backend
reinicia
([`observabilidade.py#L33-L54`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/observabilidade.py#L33-L54)).

`GET /api/health` testa o banco com `SELECT 1` e devolve as métricas: 200 com
`"status": "online"` ou 503 com `"status": "degradado"` e
`"database": "indisponivel"`
([`app.py#L123-L154`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/app.py#L123-L154)).

**Limitação:** não há exportação para ferramentas externas (Prometheus, OpenTelemetry).
Para um protótipo local, log no terminal e `/api/health` bastam.

## 7.2 Tratamento de erros

| Situação | Onde é tratada | Resposta |
|---|---|---|
| Arquivo ausente ou de tipo não aceito | Rota | 400, mensagem em português |
| Vídeo já processado | Facade lança `VideoJaProcessado`; rota traduz | 409 com `process_id` |
| Nenhuma embalagem no vídeo | Facade lança `NenhumaEmbalagemEncontrada`; rota traduz | 422 |
| Recurso inexistente | Rota | 404 |
| Erro inesperado | Rota registra com `logger.exception` (pilha completa e request id) | 500 |

Regras seguidas:

- A regra de negócio lança exceções com nome do domínio; só a rota conhece HTTP.
- Nenhum erro é engolido em silêncio: todo `except Exception` registra no log.

```python
    except Exception as error:
        logger.exception("detect-video: falha ao processar o vídeo %s", filename)
        return jsonify({"error": str(error)}), 500

    finally:
        if upload_path.exists():
            upload_path.unlink()
```

Evidência: [`app.py#L396-L402`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/app.py#L396-L402).
O `finally` apaga o vídeo enviado em qualquer caso.

## 7.3 Transações e recursos

A gravação de um processo (processo, gabarito, eventos e inspeções) é uma única
transação: ou tudo é gravado, ou nada.

```python
            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()
```

Evidência: [`servico_inspecao.py#L301-L308`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L301-L308).
Testado por `test_facade_desfaz_gravacao_quando_falha`.

No repositório, a conexão é aberta e fechada por um gerenciador de contexto
([`repositorio.py#L23-L29`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/repositorio.py#L23-L29)).

## 7.4 Configuração

| Variável | Padrão | Uso |
|---|---|---|
| `IVIS_DB_PATH` | `backend/ivis.db` | Caminho do banco SQLite. Testes e validações usam uma cópia temporária. |
| `IVIS_LOG_LEVEL` | `INFO` | Nível do log (`DEBUG`, `INFO`, `WARNING`...). |

```python
# IVIS_DB_PATH permite testar com uma cópia do banco sem tocar no ivis.db real.
DATABASE_PATH = Path(os.environ.get("IVIS_DB_PATH") or Path(__file__).parent / "ivis.db")
```

Evidência: [`database.py#L5-L6`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/database.py#L5-L6)

Os caminhos no código são relativos ao próprio arquivo (`Path(__file__).parent`).
Nenhum caminho absoluto da máquina e nenhuma credencial estão no repositório.

## 7.5 Qualidade automatizada e CI (PRs 03, 04, 05 e 10)

| Ferramenta | Configuração | O que verifica |
|---|---|---|
| Ruff | `pyproject.toml` | Erros, imports não usados, ordem de imports e formatação do Python |
| ESLint | `eslint.config.mjs` | Erros e boas práticas do React |
| Prettier | `.prettierrc.json` | Formatação do JavaScript |
| pytest | `tests/` | 60 testes do backend, sem YOLO e sem EasyOCR |

O GitHub Actions roda três jobs em todo Pull Request e push para a `main`:

| Job | Passos |
|---|---|
| Backend (Ruff) | `ruff check` e `ruff format --check` em `backend` e `tests` |
| Backend (testes) | instala `backend/requirements-dev.txt` e roda `pytest` |
| Frontend | `npm ci`, ESLint (`--max-warnings 0`), Prettier `--check` e `npm run build` |

Evidência: [`.github/workflows/ci.yml`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/.github/workflows/ci.yml).
O workflow só tem permissão de leitura (`contents: read`).

Os testes usam sempre um banco temporário (`IVIS_DB_PATH`), nunca o `ivis.db` real.
