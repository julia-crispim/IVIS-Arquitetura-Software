# 8. Conclusão

## 8.1 O que foi feito

O trabalho reorganizou o código e a documentação do IVIS sem mudar as
funcionalidades, a aparência das telas nem o modelo YOLO treinado.

| PR | Entrega | ADR |
|---|---|---|
| 03 | Ruff no backend | 0002 |
| 04 | ESLint e Prettier no frontend | 0002 |
| 05 | GitHub Actions | 0002 |
| 06 | Strategy na extração do OCR | 0005 |
| 07 | Adapter no detector YOLO | 0005 |
| 08 | Facade na inspeção de vídeo | 0005 |
| 09 | Observabilidade e tratamento de erros | 0004 |
| 10 | SOLID, Clean Code (repositório, remoção de duplicação) e testes no CI | 0003, 0002 |
| 11 a 15 | Documentação, diagramas C4 e ADRs | 0001 |

## 8.2 Resultados medidos

| Medida | Antes (PR 09) | Depois (PR 10) |
|---|---|---|
| Linhas de `backend/app.py` | 849 | 664 |
| `get_connection()` em `app.py` | 15 | 8 |
| Testes automatizados (pytest) | 51 | 60 |

- Os 60 testes rodam sem ultralytics e sem easyocr instalados.
- Ruff, ESLint e Prettier sem problemas no código final.
- Vídeo real da linha (39,5 s, 8 embalagens): mesmas respostas antes e depois da
  refatoração (200 no primeiro envio, 409 no segundo, 200 com reprocessar),
  processado em 53,7 a 59,9 s em CPU.

## 8.3 Relação entre atributos de qualidade e decisões

| Atributo | Decisões |
|---|---|
| Adequação funcional | Gabarito só com 3 leituras iguais; testes de regressão contra o algoritmo original |
| Confiabilidade | Transação única com rollback; 409 para vídeo repetido; `/api/health` |
| Manutenibilidade | Strategy, Adapter, Facade, Repository; remoção de duplicação; Ruff, ESLint e Prettier |
| Testabilidade | Dependências trocáveis no construtor; banco temporário (`IVIS_DB_PATH`); CI |
| Desempenho (diagnóstico) | Tempo por etapa no log (detecção e OCR) |

## 8.4 Limitações e próximos passos

- **Processamento síncrono:** o operador espera cerca de 1 minuto por vídeo. Próximo
  passo: fila de tarefas e acompanhamento do progresso na tela.
- **SQL restante em `app.py`:** rotas de processos, gabarito e importação de imagens.
  Próximo passo: aplicar o mesmo repositório.
- **Rotas num único arquivo:** separar em Blueprints do Flask.
- **Segurança:** sem autenticação e com CORS liberado; aceitável só para uso local.
- **CI sem modelo real:** o YOLO e o EasyOCR são validados à parte, com o vídeo da
  linha, e não em cada Pull Request.
- **Observabilidade local:** métricas em memória, sem exportação para ferramentas
  externas.

## 8.5 Considerações finais

Os padrões e princípios foram aplicados onde havia um problema concreto, e cada
mudança foi feita com testes antes e depois. O resultado é um código em que trocar o
OCR, o modelo de detecção ou o banco afeta uma classe, e não as rotas, e em que cada
decisão está registrada num ADR.
