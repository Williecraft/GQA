# CLAUDE.md

## Project Overview

GQA (Government table Question Answering) 是基於圖神經網路的**政府開放資料表格檢索系統**。核心方法來自 TabGNN 的 TWIG (Table Web-Induced Graph) 架構，套用於台灣政府 data.gov.tw 的表格資料。

給定自然語言查詢，系統透過異構圖 GNN 檢索最相關的政府表格。

## Architecture

```
GQA/
├── config/
│   └── settings.py          # 集中式設定 (路徑、超參數、資料集)
├── src/
│   ├── api/
│   │   └── service.py       # 高階統一 API (GQAService)
│   ├── data/
│   │   ├── crawler.py       # data.gov.tw 爬蟲 (GovDataCrawler)
│   │   └── loader.py        # JSONL 資料載入 (DataLoader)
│   ├── graph/
│   │   └── builder.py       # 異構圖建構 (GraphBuilder)
│   ├── model/
│   │   ├── twig.py          # GNN 模型定義 (TWIGModel)
│   │   └── trainer.py       # 訓練管線 (Trainer)
│   └── retrieval/
│       ├── evaluator.py     # 評估指標 (Evaluator)
│       └── retriever.py     # 即時檢索 API (Retriever)
├── scripts/                  # CLI 入口
│   ├── crawl.py, build.py, train.py, evaluate.py, serve.py
├── data/table/{split}/datagov/
│   ├── table.jsonl           # 表格資料
│   └── query.jsonl           # 查詢資料 (含 ground_truth_list)
├── data/processed/{split}/datagov/
│   └── graph.pt              # PyG HeteroData
└── checkpoints/datagov/
    └── model.pt              # 訓練好的模型
```

## Common Commands

```bash
# 1. 爬取政府資料
python scripts/crawl.py --target 5000

# 2. 建構圖
python scripts/build.py --splits train dev test

# 3. 訓練模型
python scripts/train.py --epochs 30

# 4. 評估
python scripts/evaluate.py --split test

# 5. 互動式檢索
python scripts/serve.py
python scripts/serve.py --query "台北市人口統計"
```

## Web Integration (Python API)

```python
from src.api.service import GQAService

service = GQAService()
service.start()                              # 載入模型
results = service.query("政府預算支出")       # 查詢
service.batch_query(["Q1", "Q2"])            # 批次查詢
service.stop()                               # 釋放資源
```

## Data Format

**table.jsonl** - 每行一個 JSON:
```json
{"id": 0, "file_name": "datagov/123.csv", "sheet_name": "人口統計",
 "header": ["年度,人口數,增減率"], "instances": ["2023,23000000,0.1%"],
 "metadata": {"table_page_title": "統計", "source": "data.gov.tw"}}
```

**query.jsonl** - 每行一個 JSON:
```json
{"id": 0, "question": "台北市歷年人口變化", "answer": "...",
 "ground_truth_list": [{"id": 42}]}
```

## Key Design

- **Dataset**: `datagov`，key_fields = `("id",)`
- **Graph**: 3 node types (table, column, page) + 6 edge types + reverse edges
- **Model**: GraphSAGE → to_hetero → GraphNorm → MLP → L2 normalize
- **Training**: InfoNCE + Hard Negative Margin Loss, AdamW + Cosine LR, Early Stopping
- **Embedding**: `BAAI/bge-m3` (1024-dim)

## Dependencies

```
torch, torch_geometric, sentence-transformers, requests, numpy, tqdm
```
