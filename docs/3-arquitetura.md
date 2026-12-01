# 3. Arquitetura

A arquitetura é descrita com o modelo C4 (contexto, containers e componentes). Os
diagramas estão em `diagrams/`, escritos em Mermaid, e o GitHub os desenha direto
no navegador.

| Nível | Diagrama | Pergunta que responde |
|---|---|---|
| 1 | [Contexto](../diagrams/c4-1-contexto.md) | Quem usa o IVIS e com o que ele se relaciona? |
| 2 | [Containers](../diagrams/c4-2-containers.md) | Quais são as partes executáveis e como conversam? |
| 3 | [Componentes](../diagrams/c4-3-componentes.md) | Como a API está organizada por dentro? |

Os links de evidência usam `64359e0fdb8a84ba5e678528584e50a242f49a56`, o commit de merge do PR 10.

## 3.1 Estilo arquitetural

O IVIS é um **monólito modular em camadas**, com cliente e servidor separados:

- **Cliente:** uma SPA React (`src/App.jsx`) que só fala com a API por JSON/HTTP.
- **Servidor:** uma API Flask, organizada em camadas:

| Camada | Módulos | Responsabilidade |
|---|---|---|
| Apresentação (HTTP) | `app.py` | Validar a entrada, chamar o serviço e montar a resposta e o código HTTP. |
| Serviço / aplicação | `servico_inspecao.py` (Facade), `gabarito.py` | Orquestrar o fluxo de inspeção e aplicar as regras do gabarito. |
| Integração com IA | `yolo_detector.py` (Adapter), `ocr_processor.py` (Strategy) | Isolar o ultralytics e o EasyOCR atrás de interfaces próprias. |
| Dados | `repositorio.py` (Repository), `database.py` | SQL e conexões com o SQLite. |
| Transversal | `observabilidade.py`, `texto.py`, `imagens.py` | Logs e métricas; utilitários compartilhados. |

A regra de dependência é de cima para baixo: as rotas conhecem o serviço e o
repositório; o serviço conhece as interfaces de detecção e OCR; nenhum módulo de
baixo importa `app.py`.

**Por que não microsserviços?** É um protótipo em uma única estação, com um único
usuário por vez e sem rede corporativa. Um monólito é mais simples de instalar,
testar e depurar. A separação em módulos com interfaces (Adapter, Strategy, Facade,
Repository) deixa aberta a possibilidade de extrair, por exemplo, a inferência para
outro processo no futuro.

## 3.2 Containers (C4 nível 2)

| Container | Tecnologia | Observação |
|---|---|---|
| Frontend | React + Vite | Chama a API na porta 5000 do mesmo host ([`src/App.jsx#L91`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/src/App.jsx#L91)). |
| API | Flask | Sobe sem carregar o YOLO nem o EasyOCR; eles são carregados na primeira utilização. |
| Banco | SQLite | Caminho configurável por `IVIS_DB_PATH` (testes usam banco temporário). |
| Modelo | `best_v3.pt` | Só leitura; não é retreinado neste trabalho. |

```python
# IVIS_DB_PATH permite testar com uma cópia do banco sem tocar no ivis.db real.
DATABASE_PATH = Path(os.environ.get("IVIS_DB_PATH") or Path(__file__).parent / "ivis.db")
```

Evidência: [`backend/database.py#L5-L6`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/database.py#L5-L6)

## 3.3 Componentes da API (C4 nível 3)

### Rotas finas

A rota de vídeo só valida o arquivo, chama a Facade e traduz o resultado e as exceções
em códigos HTTP (200, 409, 422, 500). O arquivo enviado é sempre apagado no `finally`.

```python
    try:
        resultado = InspecaoVideoFacade().inspecionar(
            upload_path, filename, reprocessar=request.form.get("reprocessar") == "1"
        )
        return jsonify({"message": "Vídeo processado com sucesso", **resultado}), 200
```

Evidência: [`backend/app.py#L354-L402`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/app.py#L354-L402)

As rotas de inspeções e feedbacks usam um único `RepositorioInspecoes`
([`backend/app.py#L109`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/app.py#L109)).

### Facade: fluxo de inspeção de vídeo

```python
    def __init__(self, detectar_embalagens=None, ler_embalagem=None, conectar=None):
        self._detectar = detectar_embalagens or detect_video_packages
        self._ler = ler_embalagem or processar_embalagem
        self._conectar = conectar or get_connection
```

Evidência: [`backend/servico_inspecao.py#L134-L143`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/servico_inspecao.py#L134-L143)

### Adapter: detector

```python
class DetectorEmbalagens(Protocol):
    """Interface que o IVIS espera de qualquer detector de embalagens."""
```

Evidência: [`backend/yolo_detector.py#L34-L50`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/yolo_detector.py#L34-L50)

### Strategy: extração do OCR

```python
# Estratégia usada pelo sistema: linhas primeiro, cartucho como reserva.
EXTRACAO_PADRAO: EstrategiaExtracao = ExtracaoEmCadeia([ExtracaoPorLinhas(), ExtracaoCartucho()])
```

Evidência: [`backend/ocr_processor.py#L445-L450`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/ocr_processor.py#L445-L450)
e [`backend/ocr_processor.py#L507-L508`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/ocr_processor.py#L507-L508)

### Repository: acesso a dados

Evidência: [`backend/repositorio.py#L17-L29`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/repositorio.py#L17-L29)

Os padrões são detalhados em [6-gof.md](6-gof.md) e os princípios em
[4-solid.md](4-solid.md).

## 3.4 Visão dinâmica: envio de um vídeo

```mermaid
sequenceDiagram
    actor Operador
    participant UI as Frontend (App.jsx)
    participant Rota as app.py /api/detect-video
    participant F as InspecaoVideoFacade
    participant D as Detector (AdaptadorYolo)
    participant O as OCR (Strategy)
    participant G as gabarito.py
    participant DB as SQLite

    Operador->>UI: escolhe o vídeo
    UI->>Rota: POST /api/detect-video (multipart)
    Rota->>Rota: valida extensão, salva em uploads/
    Rota->>F: inspecionar(caminho, nome, reprocessar)
    F->>DB: já existe processo com este hash?
    alt vídeo repetido e sem reprocessar
        F-->>Rota: VideoJaProcessado
        Rota-->>UI: 409
    else
        F->>D: detecta e rastreia (YOLO + ByteTrack)
        D-->>F: embalagens com recortes
        loop cada embalagem
            F->>O: lê lote, fabricação e validade
        end
        F->>G: definir_gabarito (3 primeiras) e classificar
        F->>DB: grava processo, gabarito e inspeções (uma transação)
        F-->>Rota: process_id, gabarito, inspeções
        Rota-->>UI: 200 + JSON
    end
    Rota->>Rota: apaga o arquivo enviado
```

## 3.5 Implantação

Tudo roda numa única máquina Windows da linha, com Python e Node.js portáteis:

| Processo | Comando (a partir da raiz do projeto) | Porta |
|---|---|---|
| API | `python backend/app.py` | 5000 |
| Frontend | `npm run dev` (Vite) | padrão do Vite |

O GitHub Actions (`.github/workflows/ci.yml`) não implanta: ele só roda Ruff,
pytest, ESLint, Prettier e o build do frontend em todo Pull Request.

## 3.6 Decisões relacionadas

| Decisão | ADR |
|---|---|
| Registrar decisões como ADR | 0001 |
| Ferramentas de qualidade e integração contínua | 0002 |
| Camadas do backend e Repository | 0003 |
| Observabilidade e tratamento de erros | 0004 |
| Padrões de projeto (Strategy, Adapter, Facade) | 0005 |
