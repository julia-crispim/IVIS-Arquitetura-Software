# 5. Clean Code

Práticas de código limpo aplicadas no backend, cada uma com o problema encontrado,
a mudança e a evidência. Links "depois" usam `64359e0fdb8a84ba5e678528584e50a242f49a56`; links "antes" usam
`f30ae63696efbc46978709643237f5e814d28a96`.

## 5.1 Não se repita (DRY)

### Normalização de texto

**Antes:** a remoção de acentos e a regra do prefixo "L" do lote existiam em
`gabarito.py` e de novo em `servico_inspecao.py`
([`gabarito.py#L31-L45`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/f30ae63696efbc46978709643237f5e814d28a96/backend/gabarito.py#L31-L45),
[`servico_inspecao.py#L32-L43`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/f30ae63696efbc46978709643237f5e814d28a96/backend/servico_inspecao.py#L32-L43)).
Uma mudança na regra precisava ser feita nos dois lugares.

**Depois:** uma única implementação, usada pelos dois módulos.

```python
def sem_prefixo_lote(texto: str) -> str:
    """'L2602347' -> '2602347' (o OCR lê o 'L' impresso antes do número do lote)."""
    if texto.startswith("L") and texto[1:].isdigit():
        return texto[1:]
    return texto
```

Evidência: [`backend/texto.py#L12-L31`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/texto.py#L12-L31)

### Leitura de imagem

**Antes:** `ler_imagem` em `yolo_detector.py` e `_ler_imagem` em
`ocr_processor.py`, com o mesmo código.
**Depois:** um único módulo
([`backend/imagens.py#L16-L32`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/imagens.py#L16-L32)).

### Gravação da correção do operador

**Antes:** o mesmo `INSERT INTO feedbacks` + `UPDATE inspections` em duas rotas.
**Depois:** um único método privado do repositório
([`backend/repositorio.py#L138-L166`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/repositorio.py#L138-L166)).

## 5.2 Recursos sempre liberados

**Antes:** `app.py` abria a conexão com `get_connection()` e fechava à mão em cada
caminho de saída (15 aberturas e 20 `connection.close()`). Um erro entre a
abertura e o `close()` deixava a conexão aberta.

**Depois:** o repositório usa um gerenciador de contexto; a conexão é fechada mesmo
com exceção.

```python
    @contextmanager
    def _conexao(self):
        connection = self._conectar()
        try:
            yield connection
        finally:
            connection.close()
```

Evidência: [`backend/repositorio.py#L23-L29`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/repositorio.py#L23-L29)

## 5.3 Nomes que revelam a intenção

- Classes e funções dizem o que fazem no vocabulário do domínio:
  `InspecaoVideoFacade.inspecionar`, `definir_gabarito`, `classificar`,
  `RepositorioInspecoes.registrar_feedback`, `sem_prefixo_lote`.
- Constantes nomeadas no lugar de números mágicos, com o motivo do valor:

```python
INFER_IMGSZ = 512  # mesma resolução do treino (train_args.imgsz)
TRACK_CONF = 0.10  # baixa: o ByteTrack usa caixas fracas para associar
CANDIDATE_MIN_CONF = 0.50  # mínima para um quadro virar candidato a melhor captura
MAX_AREA_RATIO = 0.40  # caixa acima disso é tratada como fundo
```

Evidência: [`backend/yolo_detector.py#L110-L113`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/yolo_detector.py#L110-L113)

- Exceções com nome de domínio em vez de códigos de retorno: `VideoJaProcessado` e
  `NenhumaEmbalagemEncontrada`
  ([`backend/servico_inspecao.py#L122-L131`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L122-L131)).

## 5.4 Funções pequenas e com um só nível de abstração

A rota de vídeo ficou com validação, uma chamada e tradução de exceções em HTTP; o
fluxo de detecção, OCR, gabarito e gravação ficou na Facade
([`backend/app.py#L354-L402`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/app.py#L354-L402)). As rotas de inspeções
e feedbacks ficaram curtas: validam, chamam o repositório e respondem
([`backend/app.py#L561-L660`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/app.py#L561-L660)).

## 5.5 Comentários que explicam o porquê

Os comentários mantidos explicam decisões que o código não mostra, por exemplo:

```python
        # O mesmo arquivo enviado de novo geraria inspeções duplicadas.
        # Só reprocessa se o operador pedir explicitamente (reprocessar=1).
```

Evidência: [`backend/servico_inspecao.py#L150-L151`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L150-L151)

## 5.6 Padronização automática

Estilo não é discutido em revisão: é verificado por ferramenta em todo Pull Request.

| Ferramenta | Escopo | PR |
|---|---|---|
| Ruff (`check` e `format`) | `backend`, `tests` | 03 e 10 |
| ESLint e Prettier | `src` | 04 |
| GitHub Actions | Ruff, pytest, ESLint, Prettier e build | 05 e 10 |

As regras não foram desativadas para esconder problemas: os avisos encontrados foram
corrigidos no código.

## 5.7 Refatoração segura

Antes de mexer nas rotas (PR 10), foram escritos 6 testes de caracterização
(`tests/test_rotas_inspecoes.py`) e executados no código antigo: "6 passed". Depois
da refatoração, os mesmos testes, sem alteração, continuaram passando. O vídeo real
também foi processado antes e depois, com respostas e banco idênticos.

## 5.8 Medidas

| Medida | Antes (PR 09) | Depois (PR 10) |
|---|---|---|
| Linhas de `backend/app.py` | 849 | 664 |
| `get_connection()` em `app.py` | 15 | 8 |
| Cópias da remoção de acentos | 2 | 1 |
| Cópias da leitura de imagem | 2 | 1 |
| Cópias do SQL de correção do operador | 2 | 1 |
| Testes automatizados | 51 | 60 |
