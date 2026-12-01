# C4 — Nível 2: Containers

Três containers, todos na mesma máquina: o frontend no navegador, a API Flask e o
arquivo SQLite. O modelo YOLO é um arquivo lido pela API.

```mermaid
C4Container
    title Diagrama de containers do IVIS

    Person(operador, "Operador / Supervisor", "Usa o sistema pelo navegador.")

    System_Boundary(ivis, "IVIS") {
        Container(spa, "Frontend", "React + Vite (src/App.jsx)", "Telas: Visão geral, Inspeção, Correção e Histórico (com exportação CSV).")
        Container(api, "API", "Python 3.12 + Flask (backend/app.py)", "Recebe o vídeo, executa detecção, rastreamento e OCR, aplica o gabarito e expõe /api/*.")
        ContainerDb(db, "Banco de dados", "SQLite (backend/ivis.db ou IVIS_DB_PATH)", "processes, gabaritos, gabarito_eventos, inspections, feedbacks.")
        Container(modelo, "Modelo de detecção", "Arquivo YOLO (backend/models/best_v3.pt)", "Treinado fora do repositório; só é lido.")
    }

    Rel(operador, spa, "Usa", "HTTP")
    Rel(spa, api, "Chama", "JSON/HTTP, porta 5000")
    Rel(api, db, "Lê e grava", "sqlite3")
    Rel(api, modelo, "Carrega na primeira utilização", "ultralytics")
```
