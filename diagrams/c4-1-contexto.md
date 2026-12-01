# C4 — Nível 1: Contexto

Quem usa o IVIS e com o que ele se relaciona. O sistema roda numa única estação da
linha, sem serviços externos.

```mermaid
C4Context
    title Diagrama de contexto do IVIS

    Person(operador, "Operador da linha", "Envia o vídeo da esteira, confirma ou corrige cada embalagem e o gabarito.")
    Person(supervisor, "Supervisor de qualidade", "Consulta indicadores e histórico de inspeções e correções.")

    System(ivis, "IVIS", "Detecta as embalagens no vídeo, lê lote, fabricação e validade e compara com o gabarito do processo.")

    System_Ext(camera, "Câmera / celular da linha", "Grava o vídeo da esteira (arquivo .mp4, .avi, .mov, .mkv ou .webm).")

    Rel(camera, operador, "Fornece o arquivo de vídeo")
    Rel(operador, ivis, "Envia vídeo, revisa resultados", "Navegador")
    Rel(supervisor, ivis, "Consulta visão geral e histórico", "Navegador")
```
