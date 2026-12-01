# 6. Padrões de projeto (GoF)

Três padrões do catálogo GoF foram aplicados, cada um para resolver um problema real
do código. A descrição de cada padrão segue o Refactoring Guru
(<https://refactoring.guru/pt-br/design-patterns>). Os links usam `64359e0fdb8a84ba5e678528584e50a242f49a56`.

| Padrão | Categoria | Onde | PR | Problema resolvido |
|---|---|---|---|---|
| Strategy | Comportamental | `backend/ocr_processor.py` | 06 | Dois algoritmos de extração do OCR misturados em `if`s |
| Adapter | Estrutural | `backend/yolo_detector.py` | 07 | Código do IVIS preso à API do ultralytics |
| Facade | Estrutural | `backend/servico_inspecao.py` | 08 | Rota de vídeo com todo o fluxo dentro dela |

Outros padrões foram avaliados e não aplicados, porque não havia problema para eles
resolverem (seção 6.5).

## 6.1 Strategy — extração dos campos do OCR

Referência: <https://refactoring.guru/pt-br/design-patterns/strategy>

**Problema.** O OCR devolve uma lista de textos. Havia dois algoritmos para tirar
deles lote, fabricação e validade: um por linhas e rótulos (L/F/V) e um antigo, por
padrões ("cartucho"). A escolha e a combinação dos dois estavam dentro de
`processar_etiqueta`.

**Solução.** Cada algoritmo virou uma classe com o mesmo método `extrair`. A função
`processar_etiqueta` (contexto) só conhece a interface.

| Papel no padrão | No IVIS |
|---|---|
| Interface da estratégia | `EstrategiaExtracao` |
| Estratégias concretas | `ExtracaoPorLinhas`, `ExtracaoCartucho`, `ExtracaoEmCadeia` |
| Contexto | `processar_etiqueta(caminho, estrategia=None)` |

```python
class EstrategiaExtracao(Protocol):
    """Interface comum: recebe os resultados do OCR e devolve os três campos."""

    nome: str

    def extrair(self, resultados) -> Campos: ...
```

Evidência: interface em
[`ocr_processor.py#L445-L450`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/ocr_processor.py#L445-L450),
estratégias concretas em
[`#L453-L500`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/ocr_processor.py#L453-L500).

A estratégia usada pelo sistema combina as duas: linhas primeiro, cartucho só para
preencher campos vazios. O resultado é o mesmo do código original.

```python
EXTRACAO_PADRAO: EstrategiaExtracao = ExtracaoEmCadeia([ExtracaoPorLinhas(), ExtracaoCartucho()])
```

Evidência: [`ocr_processor.py#L507-L508`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/ocr_processor.py#L507-L508)
e o uso no contexto em
[`#L538`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/ocr_processor.py#L538).

**Testes:** `tests/test_estrategia_extracao.py` compara a estratégia padrão com a saída
do código original nos mesmos textos de OCR.

**Consequências.** Nova forma de extração = nova classe (OCP). Custo: mais classes
pequenas num módulo que antes tinha só funções.

## 6.2 Adapter — detector de embalagens

Referência: <https://refactoring.guru/pt-br/design-patterns/adapter>

**Problema.** O código de imagem e de vídeo usava direto os objetos `Results` e
`Boxes` do ultralytics (`boxes.xyxy.cpu().numpy()` etc.). Trocar o modelo ou testar
sem o YOLO instalado não era possível.

**Solução.** O IVIS define a interface que espera (`DetectorEmbalagens`) e os seus
próprios tipos (`Deteccao`, `ResultadoDeteccao`). O `AdaptadorYolo` traduz a API do
ultralytics para essa interface.

| Papel no padrão | No IVIS |
|---|---|
| Interface do cliente (Target) | `DetectorEmbalagens` |
| Serviço adaptado (Adaptee) | `ultralytics.YOLO` (`predict` e `track`) |
| Adaptador | `AdaptadorYolo` |
| Cliente | `detect_image` e `detect_video_packages` |

```python
class DetectorEmbalagens(Protocol):
    """Interface que o IVIS espera de qualquer detector de embalagens."""

    def detectar(self, imagem, conf: float) -> ResultadoDeteccao: ...

    def rastrear(self, quadro, conf: float, imgsz: int, reiniciar: bool) -> list[Deteccao]: ...
```

Evidência: interface em
[`yolo_detector.py#L34-L39`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/yolo_detector.py#L34-L39),
adaptador em
[`#L42-L92`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/yolo_detector.py#L42-L92).

```python
    def detectar(self, imagem, conf: float) -> ResultadoDeteccao:
        resultado = self._obter_modelo().predict(source=imagem, conf=conf, verbose=False)[0]
        boxes = resultado.boxes
        if boxes is None or len(boxes) == 0:
            return ResultadoDeteccao(deteccoes=[])
```

O cliente recebe o detector como parâmetro opcional; sem ele, usa o YOLO do projeto
([`yolo_detector.py#L98-L103`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/yolo_detector.py#L98-L103)).

**Testes:** `tests/test_adaptador_detector.py` usa um detector falso com a mesma
interface. O modelo `best_v3.pt` e os parâmetros de inferência não foram alterados.

**Consequências.** Outro modelo entra como outro adaptador. O modelo YOLO é carregado
só na primeira chamada. Custo: uma camada a mais entre o código e a biblioteca.

## 6.3 Facade — inspeção de vídeo

Referência: <https://refactoring.guru/pt-br/design-patterns/facade>

**Problema.** A rota `POST /api/detect-video` fazia tudo: hash do vídeo, consulta de
duplicado, detecção, OCR, gabarito, classificação e gravação. Era difícil de ler e só
podia ser testada pelo HTTP, com YOLO e EasyOCR.

**Solução.** `InspecaoVideoFacade` oferece uma única operação, `inspecionar`, que
coordena os subsistemas. A rota só valida o arquivo, chama a Facade e traduz o
resultado em HTTP.

| Papel no padrão | No IVIS |
|---|---|
| Facade | `InspecaoVideoFacade.inspecionar` |
| Subsistemas | detector (Adapter), OCR (Strategy), `gabarito.py`, SQLite |
| Cliente | rota `detect_video` em `app.py` |

```python
        resultado = InspecaoVideoFacade().inspecionar(
            upload_path, filename, reprocessar=request.form.get("reprocessar") == "1"
        )
        return jsonify({"message": "Vídeo processado com sucesso", **resultado}), 200
```

Evidência: Facade em
[`servico_inspecao.py#L134-L143`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L134-L143),
uso pela rota em
[`app.py#L376-L379`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/app.py#L376-L379).

Situações de negócio viram exceções com nome do domínio
([`servico_inspecao.py#L122-L131`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L122-L131)),
e a rota as traduz em 409 e 422
([`app.py#L381-L394`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/app.py#L381-L394)).

**Testes:** `tests/test_facade_inspecao.py` roda o fluxo inteiro com detector e
leitor falsos e um banco temporário. O vídeo real deu as mesmas respostas antes e
depois (200, 409, 200 com reprocessar).

**Consequências.** A rota ficou curta e o fluxo ficou testável. Custo: a Facade é um
ponto central; se crescer demais, deve ser dividida.

## 6.4 Como os três se combinam

```mermaid
flowchart LR
    R["Rota detect-video<br/>(app.py)"] --> F["InspecaoVideoFacade<br/>(Facade)"]
    F --> D["DetectorEmbalagens<br/>(Adapter: AdaptadorYolo)"]
    F --> O["processar_etiqueta<br/>(Strategy: EXTRACAO_PADRAO)"]
    F --> G["gabarito.py"]
    F --> B[("SQLite")]
    D --> Y["ultralytics YOLO + ByteTrack"]
    O --> E["EasyOCR"]
```

## 6.5 Padrões avaliados e não aplicados

| Padrão | Motivo |
|---|---|
| Singleton | O detector padrão já é criado uma vez (`obter_detector`); uma classe Singleton só acrescentaria código. |
| Factory Method | Há um só detector e uma só configuração de OCR; não há família de objetos para criar. |
| Observer | Não há eventos com vários interessados; o processamento é síncrono. |
| Template Method | As estratégias de extração não têm passos comuns que justifiquem uma classe base. |

O padrão Repository (`RepositorioInspecoes`, PR 10) não é do catálogo GoF; está
descrito em [4-solid.md](4-solid.md) e [5-clean-code.md](5-clean-code.md).
