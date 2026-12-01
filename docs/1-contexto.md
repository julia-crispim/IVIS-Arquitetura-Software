# 1. Contexto do sistema

## 1.1 O que é o IVIS

O IVIS (Inspeção Visual Inteligente) é um protótipo de inspeção de embalagens de
medicamento em linha de produção. O operador envia um vídeo da esteira. O sistema
localiza cada embalagem, lê a etiqueta (lote, fabricação e validade) e compara a
leitura com o gabarito do lote. Depois, o operador confirma ou corrige o resultado.

O produto usado no protótipo é o Paracetamol 750 mg.

## 1.2 Problema

A conferência de lote, fabricação e validade costuma ser visual e manual. Uma etiqueta
com lote trocado, data errada ou impressão ilegível pode passar sem ser percebida. O
IVIS automatiza a primeira leitura e mantém o operador como responsável pela decisão
final, com histórico do que a IA leu e do que o operador corrigiu.

## 1.3 Usuários

| Usuário | O que faz no sistema |
|---|---|
| Operador da linha | Envia o vídeo, acompanha a análise, confirma ou corrige cada embalagem e confirma o gabarito quando ele fica pendente. |
| Supervisor de qualidade | Consulta a visão geral (indicadores) e o histórico de inspeções e correções. |

## 1.4 Funcionalidades

As telas do frontend (`src/App.jsx`) são:

- **Visão geral:** total de inspeções, conformes, não conformes e pendentes.
- **Inspeção:** envio de vídeo, lista de embalagens detectadas, leitura de cada uma,
  gabarito do processo e botão para confirmar o resultado.
- **Correção pelo operador:** ajuste da leitura e do veredito.
- **Histórico:** registros salvos, com filtro e exportação.

## 1.5 Regra principal: gabarito por processo

Cada vídeo enviado é um **processo**, e cada processo tem o seu próprio gabarito. As
três primeiras embalagens válidas (pela ordem de entrada na cena) são as referências.
Um campo só é definido automaticamente quando as três leituras concordam. Se houver
divergência, o gabarito fica "Pendente de confirmação" e o operador precisa informar
o valor correto. Nenhum valor é escolhido por maioria ou ao acaso.

```python
    for campo in CAMPOS:
        normalizados = {normalizar_valor(campo, e[campo]) for e in referencias}
        if len(normalizados) == 1:
            resultado[campo] = referencias[0][campo]
        else:
            resultado["divergencias"].append(
```

Evidência: [`backend/gabarito.py#L81-L86`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/gabarito.py#L81-L86)

Cada embalagem é comparada só com o gabarito do seu processo
([`backend/gabarito.py#L102-L123`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/gabarito.py#L102-L123)).
Enquanto o gabarito está pendente, as embalagens ficam como "Aguardando gabarito".

## 1.6 Fluxo de uma inspeção de vídeo

1. O operador envia o vídeo pela tela de Inspeção (`POST /api/detect-video`).
2. O backend calcula o hash do arquivo. Se o mesmo vídeo já foi processado, responde
   409, a não ser que o operador peça para reprocessar.
3. O YOLO (modelo `best_v3.pt`) detecta as embalagens e o ByteTrack acompanha cada uma
   ao longo dos quadros, para que cada embalagem seja contada uma única vez.
4. O EasyOCR lê os recortes de cada embalagem. Várias leituras são combinadas por
   votação.
5. O gabarito do processo é definido (seção 1.5) e cada embalagem é classificada como
   "Conforme", "Não Conforme" ou "Aguardando gabarito".
6. Processo, gabarito, eventos do gabarito e inspeções são gravados no SQLite numa
   única transação.
7. O operador confirma ou corrige cada resultado. As correções ficam na tabela
   `feedbacks`.

## 1.7 Tecnologias

| Camada | Tecnologia |
|---|---|
| Frontend | React + Vite (JavaScript), ícones lucide-react |
| Backend | Python 3.12, Flask, flask-cors |
| Visão computacional | Ultralytics YOLO (modelo próprio `backend/models/best_v3.pt`), ByteTrack, OpenCV |
| OCR | EasyOCR (CPU) |
| Banco de dados | SQLite (`backend/ivis.db`; caminho alternativo pela variável `IVIS_DB_PATH`) |
| Qualidade | Ruff (Python), ESLint e Prettier (JavaScript), pytest, GitHub Actions |

O frontend chama a API na porta 5000 do mesmo host
([`src/App.jsx#L91`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/src/App.jsx#L91)).

## 1.8 Dados

O banco tem cinco tabelas
([`backend/database.py#L22-L103`](https://github.com/julia-crispim/IVIS-Arquitetura-Software/blob/64359e0fdb8a84ba5e678528584e50a242f49a56/backend/database.py#L22-L103)):

| Tabela | Conteúdo |
|---|---|
| `processes` | Um registro por vídeo enviado (nome, total de embalagens, hash do vídeo). |
| `gabaritos` | O gabarito de cada processo (valores, status, origem, divergências, leituras de referência). |
| `gabarito_eventos` | Histórico de definição, confirmação e correção do gabarito. |
| `inspections` | Uma linha por embalagem: leitura, valor esperado, veredito da IA e do operador. |
| `feedbacks` | Correções feitas pelo operador. |

## 1.9 Restrições

- O sistema roda localmente, em CPU. Não há serviço em nuvem nem autenticação: é um
  protótipo acadêmico para uso numa estação da linha.
- O modelo YOLO foi treinado fora deste repositório e não é alterado pelo trabalho.
- O processamento de um vídeo é síncrono: a requisição só responde quando todas as
  embalagens foram lidas (ver desempenho em [2-qualidade.md](2-qualidade.md)).
- O banco é um arquivo SQLite local; os testes usam sempre um banco temporário.

## 1.10 Escopo deste trabalho

O trabalho de Padrões e Arquitetura de Software não muda as funcionalidades nem a
aparência do sistema. Ele organiza o código e a documentação:

| PR | Tema |
|---|---|
| 03 a 05 | Ferramentas de qualidade: Ruff, ESLint/Prettier e GitHub Actions |
| 06 a 08 | Padrões GoF: Strategy (OCR), Adapter (detector) e Facade (inspeção de vídeo) |
| 09 | Observabilidade (logs, request id, tempos, health) |
| 10 | SOLID e Clean Code (repositório, remoção de duplicação) e testes no CI |
| 11 a 15 | Documentação, diagramas C4 e ADRs |
