# C4 — Nível 3: Componentes da API

Módulos do backend e os padrões aplicados (PRs 06 a 10). As setas seguem as
dependências reais entre os módulos (`import`).

```mermaid
C4Component
    title Diagrama de componentes da API (backend/)

    Container(spa, "Frontend", "React + Vite")
    ContainerDb(db, "SQLite", "ivis.db")

    Container_Boundary(api, "API Flask") {
        Component(rotas, "Rotas HTTP", "app.py", "Validam a entrada e montam a resposta HTTP.")
        Component(obs, "Observabilidade", "observabilidade.py", "X-Request-ID, logs, tempos por etapa e métricas.")
        Component(facade, "InspecaoVideoFacade", "servico_inspecao.py — Facade", "Uma chamada para todo o fluxo de inspeção de um vídeo.")
        Component(repo, "RepositorioInspecoes", "repositorio.py — Repository", "SQL de inspeções, feedbacks e indicadores.")
        Component(gab, "Gabarito", "gabarito.py", "Define o gabarito pelas 3 primeiras leituras e classifica cada embalagem.")
        Component(det, "Detector", "yolo_detector.py — Adapter", "DetectorEmbalagens (interface) e AdaptadorYolo (ultralytics + ByteTrack).")
        Component(ocr, "OCR", "ocr_processor.py — Strategy", "EasyOCR e estratégias de extração (por linhas, cartucho, em cadeia).")
        Component(comum, "Utilitários", "texto.py, imagens.py", "Normalização de texto e leitura/gravação de imagem.")
        Component(dbmod, "Conexão", "database.py", "get_connection() e criação das tabelas.")
    }

    Rel(spa, rotas, "Chama", "JSON/HTTP")
    Rel(rotas, facade, "POST /api/detect-video")
    Rel(rotas, repo, "Rotas de inspeções e feedbacks")
    Rel(rotas, obs, "Hooks antes/depois de cada requisição")
    Rel(facade, det, "Detecta e rastreia")
    Rel(facade, ocr, "Lê cada embalagem")
    Rel(facade, gab, "Define gabarito e classifica")
    Rel(facade, dbmod, "Grava numa transação")
    Rel(repo, dbmod, "Abre conexões")
    Rel(gab, comum, "Normaliza")
    Rel(det, comum, "Lê/grava imagens")
    Rel(ocr, comum, "Lê imagens")
    Rel(dbmod, db, "sqlite3")
```
