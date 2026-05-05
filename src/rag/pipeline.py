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
            "table_panel": {
                "title": "Retrieved Tables",
                "summary": f"TWIG 取回前 {len(used_tables)} 張相關表格，可展開查看。",
            },
        }

    @staticmethod
    def _build_prompt(question: str, prompt_context: str) -> str:
        return f"""你是一個政府開放資料表格問答助手。

請根據提供的表格內容，直接用自然、流暢、像真人助理一樣的繁體中文回答使用者。

回答規則：
1. 先直接回答問題，不要使用「直接回答：」「依據表格：」「限制：」這種標題。
2. 若答案有不確定性，請自然地在句子裡說明，不要條列。
3. 只根據提供的表格內容作答；若資料不足，就坦白說目前只能做有限判斷。
4. 可以在回答裡自然提到你主要參考了哪張表格，但不要把回答寫成模板。
5. 若使用者的問題與表格內容或政府資訊無關，請禮貌地說明你無法回答此類問題。
6. 不要提到 TWIG、RAG、LLM 這些技術細節。

{prompt_context}

使用者問題：{question}
"""
