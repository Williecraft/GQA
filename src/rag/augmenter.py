"""Augmentation utilities for retrieved tables."""

import csv
import io
from typing import Dict, List

from config.settings import Settings, get_settings


def parse_csv_line(row: str) -> List[str]:
    try:
        return next(csv.reader(io.StringIO(row)))
    except Exception:
        return [cell.strip() for cell in row.split(",")]


class TableAugmenter:
    def __init__(self, settings: Settings | None = None):
        self.cfg = settings or get_settings()

    def augment(self, question: str, retrieved_tables: List[Dict]) -> Dict:
        contexts = []
        for table in retrieved_tables:
            headers = self._parse_headers(table.get("header", []))
            trimmed_headers = headers[: self.cfg.rag_max_columns_per_table]
            preview_rows = table.get("preview_rows", [])[: self.cfg.rag_max_rows_per_table]
            parsed_rows = [
                parse_csv_line(row)[: self.cfg.rag_max_columns_per_table]
                for row in preview_rows
            ]

            contexts.append({
                "table_id": table.get("table_id", ""),
                "rank": table.get("rank", 0),
                "score": table.get("score", 0.0),
                "sheet_name": table.get("sheet_name", ""),
                "file_name": table.get("file_name", ""),
                "category": table.get("metadata", {}).get("category", ""),
                "source_url": table.get("metadata", {}).get("page_url", ""),
                "headers": trimmed_headers,
                "rows": parsed_rows,
                "summary": self._summarize_table(table, trimmed_headers, parsed_rows),
            })

        prompt_context = self._build_prompt_context(question, contexts)
        return {
            "question": question,
            "contexts": contexts,
            "prompt_context": prompt_context[: self.cfg.rag_prompt_char_limit],
        }

    @staticmethod
    def _parse_headers(header_arr: List[str]) -> List[str]:
        if not header_arr:
            return []
        return [h.strip() for h in header_arr[0].split(",") if h.strip()]

    @staticmethod
    def _summarize_table(table: Dict, headers: List[List[str]], rows: List[List[str]]) -> str:
        row_count = len(rows)
        category = table.get("metadata", {}).get("category", "")
        return (
            f"表格「{table.get('sheet_name', '')}」"
            f"來自分類「{category or '未標示'}」，"
            f"包含 {len(headers)} 個主要欄位，"
            f"目前提供 {row_count} 列預覽資料。"
        )

    def _build_prompt_context(self, question: str, contexts: List[Dict]) -> str:
        blocks = []
        for ctx in contexts:
            row_lines = []
            for idx, row in enumerate(ctx["rows"], 1):
                pairs = [
                    f"{header}={value}"
                    for header, value in zip(ctx["headers"], row)
                    if header
                ]
                row_lines.append(f"    - row {idx}: " + "; ".join(pairs))

            block = [
                f"[Table #{ctx['rank']}] {ctx['sheet_name']}",
                f"score={ctx['score']} table_id={ctx['table_id']} category={ctx['category']}",
                f"headers: {', '.join(ctx['headers']) or 'N/A'}",
                f"summary: {ctx['summary']}",
                "rows:",
                *(row_lines if row_lines else ["    - no preview rows"]),
            ]
            blocks.append("\n".join(block))

        return (
            f"User question:\n{question}\n\n"
            f"Retrieved table contexts:\n\n" + "\n\n".join(blocks)
        )
