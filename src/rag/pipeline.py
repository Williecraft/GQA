"""End-to-end RAG pipeline for GQA."""

from typing import Dict, List

from config.settings import Settings, get_settings
from src.generation.ollama_agent import OllamaAgent
from src.rag.augmenter import TableAugmenter


class RAGPipeline:
    def __init__(self, settings: Settings | None = None):
        self.cfg = settings or get_settings()
        self.augmenter = TableAugmenter(self.cfg)
        self.generator = OllamaAgent.from_settings(self.cfg)

    def answer(self, question: str, retrieved_tables: List[Dict], top_k: int | None = None) -> Dict:
        top_k = top_k or self.cfg.rag_retrieve_top_k
        used_tables = retrieved_tables[:top_k]

        augmentation = self.augmenter.augment(question, used_tables)
        prompt = self._build_prompt(question, augmentation["prompt_context"])
        answer = self.generator.query(prompt, model=self.cfg.generator_model)

        return {
            "question": question,
            "answer": answer,
            "tables": used_tables,
            "thoughts": [
                {
                    "id": "retrieve",
                    "title": "1. Retrieval",
                    "summary": f"TWIG 取回前 {len(used_tables)} 張最相關表格。",
                    "details": {
                        "top_k": top_k,
                        "tables": [
                            {
                                "rank": table.get("rank"),
                                "score": table.get("score"),
                                "sheet_name": table.get("sheet_name"),
                                "table_id": table.get("table_id"),
                            }
                            for table in used_tables
                        ],
                    },
                },
                {
                    "id": "augment",
                    "title": "2. Augmentation",
                    "summary": f"將 {len(augmentation['contexts'])} 張表格壓縮成可供生成器閱讀的結構化上下文。",
                    "details": {
                        "contexts": augmentation["contexts"],
                    },
                },
                {
                    "id": "generate",
                    "title": "3. Generation",
                    "summary": f"使用 {self.cfg.generator_model} 生成最終回答。",
                    "details": {
                        "model": self.cfg.generator_model,
                        "prompt_preview": prompt[:2000],
                    },
                },
            ],
        }

    @staticmethod
    def _build_prompt(question: str, prompt_context: str) -> str:
        return f"""你是一個政府開放資料表格問答助手。

你的任務：
1. 只根據提供的表格內容回答。
2. 若資料不足以精確回答，必須明確說明不確定之處。
3. 優先直接回答使用者問題，再補充你依據了哪些表格。
4. 回答請使用繁體中文。
5. 若可以從預覽列中觀察出答案，就直接整理；若只能部分推論，也請清楚標示。

{prompt_context}

請輸出：
- 先給一段直接回答
- 接著用「依據表格」簡短列出你主要參考的表格名稱
- 若有限制或不確定性，用「限制」說明

使用者問題：{question}
"""
