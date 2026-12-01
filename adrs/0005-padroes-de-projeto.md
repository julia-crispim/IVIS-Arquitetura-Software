# ADR 0005 — Padrões de projeto: Strategy, Adapter e Facade

**Status:** Aceito

## Contexto

Três pontos do backend estavam presos a detalhes:

1. A extração de lote e datas do OCR misturava dois algoritmos em `if`s dentro de
   `processar_etiqueta`.
2. O código de imagem e vídeo usava direto os objetos do ultralytics, o que impedia
   trocar o modelo ou testar sem o YOLO.
3. A rota `POST /api/detect-video` continha o fluxo inteiro da inspeção.

## Decisão

Aplicar um padrão GoF a cada problema, conforme o catálogo do Refactoring Guru
(<https://refactoring.guru/pt-br/design-patterns>):

| Problema | Padrão | Implementação | PR |
|---|---|---|---|
| Algoritmos de extração do OCR | Strategy | `EstrategiaExtracao`, `ExtracaoPorLinhas`, `ExtracaoCartucho`, `ExtracaoEmCadeia` | 06 |
| Dependência do ultralytics | Adapter | `DetectorEmbalagens`, `AdaptadorYolo` | 07 |
| Rota de vídeo com todo o fluxo | Facade | `InspecaoVideoFacade.inspecionar` | 08 |

O comportamento não muda: a estratégia padrão reproduz o algoritmo original, o
modelo `best_v3.pt` e os parâmetros de inferência são os mesmos, e o vídeo real deu
as mesmas respostas antes e depois.

Um padrão só é aplicado quando resolve um problema existente. Não foram criados
padrões para cumprir quantidade.

## Alternativas consideradas

- **Singleton para o detector:** a função `obter_detector` já cria uma única
  instância; uma classe a mais não traria ganho.
- **Factory Method:** só há um detector e uma configuração de OCR.
- **Observer:** não há eventos com vários interessados; o processamento é síncrono.
- **Manter como estava:** cada mudança de OCR ou modelo exigiria editar as rotas, e
  o fluxo continuaria testável só com YOLO e EasyOCR.

## Consequências

- Nova extração ou novo modelo entram como nova classe.
- O fluxo de vídeo é testado sem YOLO e sem EasyOCR.
- Custo: mais classes pequenas e uma camada entre o código e as bibliotecas.

Detalhes: [docs/6-gof.md](../docs/6-gof.md).
