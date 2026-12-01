# 2. Atributos de qualidade

Os atributos foram escolhidos a partir das características do modelo de qualidade de
produto da ISO/IEC 25010 que mais pesam para o IVIS. Para cada um há um cenário
mensurável, a decisão tomada no código e a evidência (trecho e link permanente).

Os links usam `64359e0fdb8a84ba5e678528584e50a242f49a56`, o commit de merge do PR 10 na `main`, em que todo o
código citado já está integrado.

## 2.1 Resumo

| Prioridade | Atributo (ISO/IEC 25010) | Por que importa no IVIS |
|---|---|---|
| 1 | Adequação funcional (correção) | Um lote ou data errados aprovados por engano é o pior erro possível. |
| 2 | Confiabilidade | Uma falha no meio do vídeo não pode deixar o banco com dados pela metade. |
| 3 | Manutenibilidade (modularidade, testabilidade, modificabilidade) | Modelo de visão, OCR e regras mudam com frequência num protótipo. |
| 4 | Eficiência de desempenho | O operador espera a análise do vídeo na tela. |
| 5 | Segurança | O backend recebe arquivos enviados pelo navegador. |
| 6 | Usabilidade | O operador precisa entender e corrigir o resultado rapidamente. |

## 2.2 Adequação funcional: nunca aprovar sem gabarito confiável

**Cenário:** as 3 primeiras embalagens de um vídeo têm lotes diferentes. **Resposta
esperada:** o gabarito fica pendente e nenhuma embalagem é marcada como "Conforme" até o
operador confirmar o valor. **Medida:** 0 embalagens "Conforme" com gabarito pendente.

```python
def classificar(leitura: dict, gabarito: dict | None) -> tuple[str, str]:
    """Compara uma embalagem com o gabarito do SEU processo."""
    if not gabarito or gabarito.get("status") != STATUS_DEFINIDO:
        return STATUS_AGUARDANDO, "Gabarito do processo pendente de confirmação pelo operador"
```

Evidência: [`backend/gabarito.py#L102-L105`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/gabarito.py#L102-L105)

O valor lido também é normalizado antes da comparação (acentos, espaços, prefixo "L"
do lote, ano com 2 ou 4 dígitos), para que "L2602347" e "2602347" sejam o mesmo lote
([`backend/gabarito.py#L32-L44`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/gabarito.py#L32-L44)).
O teste de regressão compara essas funções com a saída do código original.

## 2.3 Confiabilidade: tudo ou nada na gravação

**Cenário:** ocorre um erro ao gravar a 5.ª de 8 embalagens. **Resposta esperada:**
nada do processo fica no banco e o erro vai para o log. **Medida:** número de processos
no banco antes e depois da falha é o mesmo (teste
`test_facade_desfaz_gravacao_quando_falha`).

```python
            connection.commit()

        except Exception:
            connection.rollback()
            raise
```

Evidência: [`backend/servico_inspecao.py#L301-L305`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L301-L305)

**Cenário:** o operador envia o mesmo vídeo duas vezes. **Resposta esperada:** 409 e
nenhuma inspeção duplicada, a não ser que ele marque "reprocessar".

```python
        video_hash = hash_arquivo(caminho_video)
        if not reprocessar:
```

Evidência: [`backend/servico_inspecao.py#L152-L161`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L152-L161)

Resultado medido com o vídeo real da linha (PR 08 e PR 10): primeiro envio 200,
segundo envio 409, envio com reprocessar 200.

**Cenário:** o banco fica inacessível. **Resposta esperada:** `/api/health` responde
503 com `"database": "indisponivel"` em vez de "online"
([`backend/app.py#L123-L154`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/app.py#L123-L154)).

## 2.4 Manutenibilidade

**Cenário:** trocar o motor de OCR ou o modelo de detecção. **Resposta esperada:** a
mudança fica em uma classe, sem alterar rota, gabarito ou banco. **Medida:** número de
arquivos alterados.

Decisões:

- **Strategy** no OCR (PR 06) e **Adapter** no detector (PR 07): o restante do sistema
  depende de uma interface, não da biblioteca.
- **Facade** (PR 08): a rota de vídeo chama uma única operação.
- **Repository** (PR 10): as rotas de inspeção não têm SQL.
- Remoção de duplicação (PR 10): normalização de texto e leitura de imagem têm uma
  única implementação (`backend/texto.py` e `backend/imagens.py`).

```python
class InspecaoVideoFacade:
    """Facade: uma chamada para todo o fluxo de inspeção de um vídeo.

    As dependências podem ser trocadas (testes); por padrão são as do projeto.
    """

    def __init__(self, detectar_embalagens=None, ler_embalagem=None, conectar=None):
```

Evidência: [`backend/servico_inspecao.py#L134-L143`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L134-L143)

**Testabilidade.** Como as dependências podem ser trocadas no construtor, o fluxo
inteiro é testado sem YOLO e sem EasyOCR. Medidas reais (2026-11-30):

| Medida | Valor |
|---|---|
| Testes automatizados (pytest) | 60, todos passando |
| Tempo da suíte | cerca de 2 a 5 s |
| Dependências pesadas necessárias para os testes | nenhuma (sem ultralytics, sem easyocr) |
| Ruff (`check` e `format --check`) em `backend` e `tests` | sem problemas |
| ESLint e Prettier em `src` | sem problemas |

Os testes e a análise estática rodam no GitHub Actions em todo Pull Request para a
`main`
([`.github/workflows/ci.yml`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/.github/workflows/ci.yml)).

## 2.5 Eficiência de desempenho

**Cenário:** o operador envia um vídeo de 40 s da esteira. **Medida (real):** vídeo
de 39,5 s (1.188 quadros, 30 fps, 478×850), 8 embalagens, processado em 53,7 s a
59,9 s em CPU, numa máquina de desenvolvimento, sem GPU.

Esse tempo é aceitável para o protótipo, mas é a principal limitação: o processamento
é síncrono e o YOLO e o OCR rodam em CPU. Para medir onde o tempo é gasto, a Facade
registra no log a duração de cada etapa (PR 09):

```python
        with medir("deteccao_rastreamento"):
            detected_packages = self._detectar(caminho_video)
```

Evidência: [`backend/servico_inspecao.py#L163-L164`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L163-L164)

Outras decisões: os modelos (YOLO e EasyOCR) são carregados só na primeira utilização,
e não no import (o backend sobe e os testes rodam sem carregá-los).

## 2.6 Segurança

**Cenário:** um arquivo com nome malicioso (ex.: `../../app.py`) ou de outro tipo é
enviado. **Resposta esperada:** o arquivo é recusado ou salvo com nome seguro dentro
de `uploads/` e apagado ao final.

```python
    allowed_extensions = {".mp4", ".avi", ".mov", ".mkv", ".webm"}
    extension = Path(file.filename).suffix.lower()

    if extension not in allowed_extensions:
        return jsonify({"error": "Formato de vídeo não suportado"}), 400

    filename = secure_filename(file.filename)
    upload_path = UPLOAD_DIR / f"{uuid4().hex}_{filename}"
```

Evidência: [`backend/app.py#L364-L371`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/app.py#L364-L371)

Também: todo SQL usa parâmetros (`?`), nunca concatenação de valores enviados pelo
usuário; o repositório não contém credenciais. **Limitação conhecida:** não há
autenticação, e o CORS está liberado, o que é aceitável só para uso local do protótipo.

## 2.7 Usabilidade

- Mensagens de erro em português e específicas (ex.: "Formato de vídeo não
  suportado", "Este vídeo já foi processado (processo #N)...").
- O operador vê o que a IA leu, o valor esperado e o motivo da classificação, e pode
  confirmar ou corrigir cada embalagem.
- O histórico pode ser exportado em CSV.

## 2.8 Observabilidade (atributo transversal)

Cada requisição recebe um `X-Request-ID`, registrado em todas as linhas de log da
requisição, com status e duração
([`backend/observabilidade.py#L60-L90`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/observabilidade.py#L60-L90)).
Detalhes em [7-transversal.md](7-transversal.md).

## 2.9 Trade-offs

| Decisão | Ganho | Custo |
|---|---|---|
| Processamento síncrono do vídeo | Simplicidade: uma requisição, um resultado | O operador espera cerca de 1 min por vídeo |
| SQLite local | Sem servidor, instalação simples | Não serve para vários computadores ao mesmo tempo |
| Gabarito só com 3 leituras iguais | Nunca aprova com gabarito duvidoso | Mais confirmações manuais quando o OCR erra |
| Sem autenticação | Uso imediato no protótipo | Não pode ser exposto em rede aberta |
