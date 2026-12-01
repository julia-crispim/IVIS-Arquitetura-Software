# 4. Princípios SOLID

Este capítulo mostra onde cada princípio SOLID foi aplicado no backend, com o trecho de
código e o link permanente. Os links "depois" usam `64359e0fdb8a84ba5e678528584e50a242f49a56` (merge do PR 10) e
os links "antes" usam `f30ae63696efbc46978709643237f5e814d28a96` (merge do PR 09, antes da refatoração).

Os princípios foram aplicados onde resolviam um problema real do código. Não foram
criadas classes ou interfaces só para cumprir a lista.

## 4.1 S — Responsabilidade única (SRP)

> Um módulo deve ter um único motivo para mudar.

**Problema (antes):** as rotas de inspeção abriam a conexão, escreviam o SQL, faziam o
`commit`, fechavam a conexão e ainda montavam a resposta HTTP. O SQL que grava a
correção do operador aparecia em duas rotas
([antes, `app.py#L616`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/f30ae63696efbc46978709643237f5e814d28a96/backend/app.py#L616) e
[`app.py#L743`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/f30ae63696efbc46978709643237f5e814d28a96/backend/app.py#L743)).

**Solução (PR 10):** a rota só trata HTTP; o acesso a dados fica em
`RepositorioInspecoes`.

```python
    inspection = repositorio.buscar(inspection_id)

    if inspection is None:
        return jsonify({"error": "Inspeção não encontrada"}), 404

    feedback_id = repositorio.registrar_feedback(inspection_id, inspection["ai_status"], data)
```

Evidência: [`backend/app.py#L628-L648`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/app.py#L628-L648) e
[`backend/repositorio.py#L129-L166`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/repositorio.py#L129-L166)

Outras separações com o mesmo motivo:

| Módulo | Único motivo para mudar |
|---|---|
| `app.py` (rotas) | Contrato HTTP (URLs, códigos, mensagens) |
| `servico_inspecao.py` | Fluxo da inspeção de vídeo |
| `gabarito.py` | Regra do gabarito por processo |
| `repositorio.py` | SQL de inspeções e feedbacks |
| `texto.py` / `imagens.py` | Normalização de texto / leitura e gravação de imagem |
| `observabilidade.py` | Logs, request id e métricas |

## 4.2 O — Aberto/fechado (OCP)

> Aberto para extensão, fechado para modificação.

A extração dos campos do OCR é uma Strategy (PR 06). Uma nova forma de extrair lote e
datas é uma nova classe com o método `extrair`; `processar_etiqueta` não muda.

```python
class ExtracaoPorLinhas:
    """Agrupa os textos em linhas e usa os rótulos L/F/V (algoritmo principal)."""

    nome = "por_linhas"

    def extrair(self, resultados) -> Campos:
        return extrair_por_linhas(resultados)
```

Evidência: [`backend/ocr_processor.py#L453-L473`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/ocr_processor.py#L453-L473)
e a composição usada pelo sistema em
[`backend/ocr_processor.py#L507-L508`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/ocr_processor.py#L507-L508).

O mesmo vale para o detector: outro modelo entra como outra classe que segue
`DetectorEmbalagens` (PR 07).

## 4.3 L — Substituição de Liskov (LSP)

> Quem segue a interface deve poder substituir a implementação original sem quebrar
> quem a usa.

Os testes usam um detector falso no lugar do `AdaptadorYolo`. O código de vídeo e de
imagem roda igual com qualquer um dos dois, porque os dois devolvem os mesmos tipos
(`ResultadoDeteccao` e `Deteccao`).

```python
class _DetectorFixo:
    def __init__(self, deteccoes=None, por_quadro=None):
        self.deteccoes = deteccoes or []
        self.por_quadro = por_quadro or (lambda indice: [])
        self.chamadas_rastrear = []

    def detectar(self, imagem, conf):
        anotada = imagem.copy() if self.deteccoes else None
        return ResultadoDeteccao(deteccoes=list(self.deteccoes), imagem_anotada=anotada)
```

Evidência: [`tests/test_adaptador_detector.py#L24-L32`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/tests/test_adaptador_detector.py#L24-L32)
e a implementação real em
[`backend/yolo_detector.py#L61-L70`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/yolo_detector.py#L61-L70).

Na Strategy, `ExtracaoEmCadeia` também segue `EstrategiaExtracao` e pode ser usada
em qualquer lugar onde uma estratégia simples é esperada.

## 4.4 I — Segregação de interfaces (ISP)

> Nenhum cliente deve depender de métodos que não usa.

As interfaces são pequenas e feitas para quem as usa:

- `EstrategiaExtracao`: um método, `extrair`
  ([`backend/ocr_processor.py#L445-L450`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/ocr_processor.py#L445-L450)).
- `DetectorEmbalagens`: só `detectar` (imagem) e `rastrear` (vídeo), nada do
  restante da API do ultralytics (treino, exportação, validação)
  ([`backend/yolo_detector.py#L34-L39`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/yolo_detector.py#L34-L39)).

## 4.5 D — Inversão de dependência (DIP)

> Módulos de alto nível não devem depender de detalhes; ambos dependem de abstrações.

A Facade recebe as dependências no construtor. Por padrão usa as reais (YOLO, EasyOCR e
SQLite); nos testes recebe funções falsas.

```python
    def __init__(self, detectar_embalagens=None, ler_embalagem=None, conectar=None):
        self._detectar = detectar_embalagens or detect_video_packages
        self._ler = ler_embalagem or processar_embalagem
        self._conectar = conectar or get_connection
```

Evidência: [`backend/servico_inspecao.py#L140-L143`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L140-L143)

```python
def _facade(embalagens, leituras=None):
    return InspecaoVideoFacade(
        detectar_embalagens=lambda caminho: list(embalagens),
        ler_embalagem=_leitor(leituras or {}),
    )
```

Evidência: [`tests/test_facade_inspecao.py#L51-L55`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/tests/test_facade_inspecao.py#L51-L55)

O mesmo acontece em `RepositorioInspecoes(conectar=None)`
([`backend/repositorio.py#L20-L21`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/repositorio.py#L20-L21)) e em
`detect_video_packages(..., detector=None)`.

**Resultado medido:** os 60 testes rodam sem ultralytics e sem easyocr instalados
(simulação do job do CI no PR 10).

## 4.6 Limitações conhecidas

- As rotas de processos, gabarito e importação de imagens de teste ainda têm SQL em
  `app.py`. Não foram movidas no PR 10 para limitar o tamanho da mudança; o mesmo
  padrão Repository pode ser aplicado a elas.
- `app.py` ainda reúne todas as rotas num único arquivo (664 linhas). Separar em
  Blueprints do Flask é o próximo passo natural.
