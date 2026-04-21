"""Pseudo query 生成器 — 用 Ollama 本地模型為表格生成訓練/評估用查詢。

管線：
  Table → Prompt(搜尋查詢風格) → Ollama JSON mode
        → schema 驗證 → QueryValidator（禁字 + 長度）
        → Self-retrieval check（bge-m3 top-K）→ 寫入 query.jsonl
"""

from __future__ import annotations

import csv
import io
import json
import random
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from config.settings import Settings, get_settings
from src.generation.ollama_agent import OllamaAgent


PROMPT_TEMPLATE = """\
你是「台灣政府開放資料表格檢索系統」的 query 生成器。你必須為「最底下那張表格」產生使用者會在
搜尋框打的自然語言查詢。查詢必須緊扣「這張表格的主題」，不要扯到其他主題。

【最重要的觀念：這是搜尋查詢，不是 SQL 查詢】
- 使用者還沒看到這張表，他只是想找一份描述某主題的表格。
- 使用者不知道表格的欄位名稱，所以查詢不會引用欄位名。
- 使用者在搜尋框輸入的是主題關鍵字，不是精確的儲存格查找。
- 不要引用只有表格內才知道的特定值（電話號碼、身分證號、人名、精確地址、流水號、代碼）。
- 不要針對已知實體查屬性（例如「某某醫院的電話」「某某公司的地址」）— 那是使用者已經知道實體後才會做的查找，不是在「找表格」。

【查詢必須是完整的中文問句】
- 每個查詢都是**完整疑問句**，必須以「？」結尾（全形問號）。
- 不要產生沒有問號的關鍵字片語（例如「各縣市人口分佈」是不行的，要寫成「各縣市的人口分佈狀況為何？」）。
- 句中要有疑問詞或疑問尾，例如：為何、如何、是多少、有多少、哪一個、哪個、哪些、怎麼、變化如何、
  趨勢為何、分佈狀況如何、差異為何、比例多少、概況為何、排名如何。

【查詢方向建議（依表格主題靈活選用，所有例句結尾都要有「？」）】
- 時序類：「XX 的歷年變化如何？」「近幾年 XX 的趨勢為何？」「YYYY 年以來 XX 變化多少？」
- 比較類：「各縣市的 XX 差異為何？」「哪個地方 XX 最多？」
- 排名類：「XX 最高的是哪個縣市？」「前幾名 XX 是哪些？」
- 分佈類：「XX 的分佈狀況如何？」「XX 在各 YY 上的比例為何？」
- 概況類：「目前 XX 的狀況如何？」「YYYY 年 XX 的概況為何？」
- 主題描述類：「有沒有關於 XX 的統計資料？」「XX 的政府公開資料有哪些？」

把上面的「XX」「YY」換成**表格實際的主題關鍵字**（依 category、page_title、sheet_name 和表格預覽判斷）。

【範例（僅示範句型風格，不要複製這些主題！）】
假設某張表的主題是「退休金提繳人數」，好的查詢會長這樣：
- 從 2019 年開始，各地區的退休金提繳人數變化趨勢為何？
- 哪個地區的退休金提繳人數在過去五年內最快速增加？
- 各縣市的退休金提繳人數差異如何？
- 退休金提繳人數的分佈狀況為何？

※ 注意：這只是示範「風格」和「句型」。你為當前表格產生的查詢必須使用**當前表格的主題**，
不能抄上面的「退休金」主題（除非當前表格真的就是退休金主題）。

【壞的查詢（絕對禁止）】
(A) 引用欄位名、像 SQL 查詢的：
- 「項目」中『一般』的『本季底寄養家庭戶數』是多少？
- 從一般到原住民的『本季底寄養家庭戶數』有多大差異？
- 「年度」為 2022 時的「人口數」是多少？

(B) 已知實體查屬性（非搜尋行為）：
- 國立台灣大學醫院的地址
- 振興醫院的電話號碼
- 台北醫學大學附設醫院的電話號碼
- 新光醫院的郵遞區號
- 三軍總醫院的傳真
（這種使用者已經知道實體名，不會用檢索系統找表格。）

(C) 引用表格內特定值（使用者不會知道的）做查找：
- 哪一家醫院的電話號碼是 02-26836199？
- 身分證尾號 X 的受益人有幾位？
- 申請編號 12345 的案件狀態為何？
- 哪一家的地址包含有『板橋區大觀路』？

(D) 泛化佔位符：
- 欄位1 和欄位2 的關係？
- 第 3 欄的最大值是多少？

【硬性規則】
1. 每個查詢都是**完整疑問句**，必須以全形「？」結尾。
2. 查詢中不要用引號「」『』""''包住欄位名，用自然流暢的中文敘述。
3. 不要出現「欄位N」「第X欄」「field N」。
4. 不要把表格裡的特定 row 值當作搜尋條件（電話、門牌、ID、流水號、完整機構名）。
5. 不要生成「XX 機構的電話/地址/傳真/郵遞區號/開業日期」這種已知實體查屬性的查詢。
6. 優先生成：趨勢、比較、排名、分佈、總和、概況、主題式提問。
7. 查詢長度 10 ~ 80 個字，像一般人在搜尋框會打的疑問句。
8. 所有查詢必須用表格的語言（繁體中文表格 → 繁體中文查詢）。
9. 查詢必須**緊扣當前表格的主題**（不要冒出無關主題）。

【輸出格式】
必須是可以直接被 Python json.loads() 解析的合法 JSON，禁止 markdown、禁止 code fence、禁止前後額外文字。

{{"questions": ["query1", "query2", ...]}}

查詢數量：{n_min} ~ {n_max} 個。

===========================================
以下才是你真正要為其生成查詢的「當前表格」：
===========================================

表格主題資訊（請依此判斷查詢主題）
- 資料類別（category）：{category}
- 頁面標題：{page_title}
- 檔案名稱：{file_name}
- Sheet 名稱：{sheet_name}
- 資料來源：{page_url}

表格預覽（前 {preview_rows} 列，CSV 格式；僅供你理解主題內容，不要把欄位名直接寫進查詢）：
{table_csv_preview}

請根據「當前表格」的主題，產生 {n_min} ~ {n_max} 個自然搜尋查詢，輸出合法 JSON。
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_GENERIC_FIELD_RE = re.compile(
    r"(欄位\s*\d+|欄位\s*[A-Za-z]|第\s*\d+\s*欄|field\s*\d+|column\s*\d+)",
    flags=re.IGNORECASE,
)

# 特定 row 值樣式（電話、身分證、長 ID、精確地址門牌等）
_SPECIFIC_VALUE_RE = re.compile(
    r"("
    r"0\d[-\s\d]{6,}\d"                    # 電話：02-1234567 / 02-2312 3456 / 0912345678
    r"|\d{4,}-\d{3,}"                      # 4+碼橫槓連接長編碼
    r"|[A-Z]\d{9}"                         # 身分證格式
    r"|\d{7,}\s*號"                        # 流水號「1234567 號」
    r")"
)


def _clean_cell(x) -> str:
    if x is None:
        return ""
    return str(x).replace("\r\n", " ").replace("\n", " ").replace("\r", " ").strip()


def _parse_csv_row(s: str) -> list[str]:
    s = _clean_cell(s)
    if not s:
        return []
    try:
        return next(csv.reader(io.StringIO(s)))
    except Exception:
        return [s]


def table_to_csv(jtable: dict, top: int = 20) -> str:
    """把 JSONL 內的表格 dict 轉成 CSV preview 字串。"""
    header = jtable.get("header", [])
    if isinstance(header, str):
        header = _parse_csv_row(header)
    elif isinstance(header, list):
        if len(header) == 1 and isinstance(header[0], str) and ("," in header[0]):
            header = _parse_csv_row(header[0])
        else:
            header = [_clean_cell(h) for h in header]
    else:
        header = [_clean_cell(header)]

    instances = jtable.get("instances", [])
    rows = instances if top is None else instances[: int(top)]

    parsed_rows = []
    for r in rows:
        if isinstance(r, str):
            parsed_rows.append([_clean_cell(x) for x in _parse_csv_row(r)])
        elif isinstance(r, list):
            parsed_rows.append([_clean_cell(x) for x in r])
        else:
            parsed_rows.append([_clean_cell(r)])

    ncol = len(header)
    if ncol == 0:
        ncol = max((len(row) for row in parsed_rows), default=1)
        header = [f"col_{i}" for i in range(ncol)]

    fixed = []
    for row in parsed_rows:
        if len(row) < ncol:
            row = row + [""] * (ncol - len(row))
        elif len(row) > ncol:
            row = row[:ncol]
        fixed.append(row)

    return pd.DataFrame(fixed, columns=header).to_csv(index=False)


def parse_json_lenient(raw: str) -> dict:
    """寬鬆 JSON 解析：先直接 json.loads，失敗時剝除 markdown fence 再試。"""
    if raw is None:
        raise ValueError("empty response")
    s = raw.strip()
    try:
        return json.loads(s)
    except Exception:
        pass
    s = s.replace("```json", "").replace("```", "").strip()
    start = s.find("{")
    end = s.rfind("}")
    if start == -1 or end == -1 or start >= end:
        raise ValueError("no JSON object found")
    return json.loads(s[start : end + 1])


def validate_schema(obj) -> tuple[bool, str]:
    """驗證 LLM 輸出是否符合 {questions: [...]} schema。"""
    if not isinstance(obj, dict):
        return False, "not a dict"
    if "questions" not in obj:
        return False, "missing 'questions' key"
    if not isinstance(obj["questions"], list) or not all(isinstance(q, str) for q in obj["questions"]):
        return False, "questions not list[str]"
    if len(obj["questions"]) == 0:
        return False, "empty questions"
    return True, ""


# ---------------------------------------------------------------------------
# Validator
# ---------------------------------------------------------------------------

@dataclass
class ValidationResult:
    ok: bool
    reason: str = ""


class QueryValidator:
    """針對單一 question 做品質檢查（搜尋查詢風格）。"""

    def __init__(self, min_len: int = 10, max_len: int = 80):
        self.min_len = min_len
        self.max_len = max_len

    def validate(self, question: str) -> ValidationResult:
        q = (question or "").strip()
        if not q:
            return ValidationResult(False, "empty")
        if len(q) < self.min_len:
            return ValidationResult(False, f"too_short(<{self.min_len})")
        if len(q) > self.max_len:
            return ValidationResult(False, f"too_long(>{self.max_len})")
        # 必須是完整疑問句，結尾為問號
        if q[-1] not in "？?":
            return ValidationResult(False, "not_question_form")
        if _GENERIC_FIELD_RE.search(q):
            return ValidationResult(False, "generic_field_ref")
        if _SPECIFIC_VALUE_RE.search(q):
            return ValidationResult(False, "specific_value_lookup")
        # 引號包住的 token 通常是在引用欄位名，不符合搜尋查詢風格
        if q.count("「") + q.count("『") + q.count('"') + q.count("\u201c") >= 1:
            return ValidationResult(False, "bracket_ref")
        return ValidationResult(True, "")


# ---------------------------------------------------------------------------
# Self-retrieval filter (bge-m3)
# ---------------------------------------------------------------------------

class SelfRetrievalFilter:
    """用 bge-m3 embedding 檢查 query 是否真的能檢索到來源 table。"""

    def __init__(self, tables: list[dict], settings: Settings, top_k: int = 20):
        from sentence_transformers import SentenceTransformer
        import torch

        self.cfg = settings
        self.top_k = top_k
        self._torch = torch
        self._model = SentenceTransformer(self.cfg.embed_model, device=self.cfg.device)

        texts = [self._table_text(t) for t in tables]
        self._table_ids = [t["id"] for t in tables]
        embs = self._model.encode(
            texts,
            batch_size=self.cfg.embed_batch_size,
            convert_to_tensor=True,
            show_progress_bar=True,
            normalize_embeddings=True,
        )
        self._table_embs = embs
        self._id_to_row = {tid: i for i, tid in enumerate(self._table_ids)}

    @staticmethod
    def _table_text(t: dict) -> str:
        header = t.get("header", [])
        if isinstance(header, list):
            header_str = " | ".join(str(h) for h in header)
        else:
            header_str = str(header)
        sheet = t.get("sheet_name", "")
        page_title = (t.get("metadata") or {}).get("table_page_title", "")
        preview_rows = t.get("instances", [])[:3]
        preview_str = " | ".join(str(r) for r in preview_rows)
        return f"{sheet} || {page_title} || {header_str} || {preview_str}"

    def query_in_top_k(self, question: str, gt_table_id) -> bool:
        if gt_table_id not in self._id_to_row:
            return False
        q_emb = self._model.encode(
            [question], convert_to_tensor=True, normalize_embeddings=True
        )
        sims = (q_emb @ self._table_embs.T).squeeze(0)
        k = min(self.top_k, sims.shape[0])
        topk_idx = self._torch.topk(sims, k=k).indices.tolist()
        topk_ids = {self._table_ids[i] for i in topk_idx}
        return gt_table_id in topk_ids


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

class QueryGenerator:
    """為一個 split 的所有 table 生成 query。"""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        agent: Optional[OllamaAgent] = None,
        model: Optional[str] = None,
        enable_self_retrieval: Optional[bool] = None,
    ):
        self.cfg = settings or get_settings()
        self.agent = agent or OllamaAgent.from_settings(self.cfg)
        self.model = model or self.cfg.query_gen_model
        self.validator = QueryValidator()
        self.enable_self_retrieval = (
            self.cfg.query_gen_enable_self_retrieval
            if enable_self_retrieval is None
            else enable_self_retrieval
        )

    def build_prompt(self, table: dict) -> str:
        meta = table.get("metadata") or {}
        return PROMPT_TEMPLATE.format(
            preview_rows=self.cfg.query_gen_preview_rows,
            n_min=self.cfg.query_gen_min_per_table,
            n_max=self.cfg.query_gen_max_per_table,
            category=meta.get("category", ""),
            page_title=meta.get("table_page_title", ""),
            file_name=table.get("file_name", ""),
            sheet_name=table.get("sheet_name", ""),
            page_url=meta.get("page_url", ""),
            table_csv_preview=table_to_csv(table, top=self.cfg.query_gen_preview_rows),
        )

    def generate_for_table(self, table: dict) -> dict:
        """為單一 table 產生 query，回傳 {questions, failures, attempts}。"""
        prompt = self.build_prompt(table)
        failures: list[str] = []

        for attempt in range(1, self.cfg.query_gen_max_retries + 1):
            try:
                raw = self.agent.generate_json(
                    prompt=prompt,
                    model=self.model,
                    temperature=self.cfg.query_gen_temperature,
                )
            except Exception as e:
                failures.append(f"attempt{attempt}_http:{type(e).__name__}")
                continue

            try:
                obj = parse_json_lenient(raw)
            except Exception as e:
                failures.append(f"attempt{attempt}_parse:{type(e).__name__}")
                continue

            ok, msg = validate_schema(obj)
            if not ok:
                failures.append(f"attempt{attempt}_schema:{msg}")
                continue

            valid_questions = []
            q_fail_reasons: list[str] = []
            for q in obj["questions"]:
                res = self.validator.validate(q)
                if res.ok:
                    valid_questions.append(q.strip())
                else:
                    q_fail_reasons.append(res.reason)

            if len(valid_questions) >= self.cfg.query_gen_min_per_table:
                return {
                    "questions": valid_questions[: self.cfg.query_gen_max_per_table],
                    "failures": failures + [f"q_fail:{r}" for r in q_fail_reasons],
                    "attempts": attempt,
                }

            failures.append(
                f"attempt{attempt}_too_few_valid({len(valid_questions)}/{self.cfg.query_gen_min_per_table}):"
                + ",".join(Counter(q_fail_reasons).keys())
            )

        return {"questions": [], "failures": failures, "attempts": self.cfg.query_gen_max_retries}

    def generate_for_split(self, split: str, limit: Optional[int] = None) -> dict:
        """跑完整 split，寫入 query_gen_output_dataset 資料夾。不動原始 datagov/。"""
        from tqdm import tqdm

        input_path = self.cfg.table_path(split)
        if not input_path.exists():
            raise FileNotFoundError(f"找不到 table.jsonl: {input_path}")

        tables: list[dict] = []
        with open(input_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    tables.append(json.loads(line))

        if limit:
            tables = tables[: int(limit)]

        if not self.agent.has_model(self.model):
            print(f"[WARN] Ollama 伺服器未回報模型 {self.model}，仍嘗試呼叫（可能失敗）。")

        sr_filter: Optional[SelfRetrievalFilter] = None
        if self.enable_self_retrieval:
            print(f"[self-retrieval] 為 {len(tables)} 張 table 建立 bge-m3 embedding 供 top-K 驗證")
            sr_filter = SelfRetrievalFilter(
                tables, self.cfg, top_k=self.cfg.query_gen_self_retrieval_top_k
            )

        out_query_path = self.cfg.query_gen_output_path(split)
        out_query_path.parent.mkdir(parents=True, exist_ok=True)
        stats_path = self.cfg.query_gen_stats_path(split)
        failed_path = self.cfg.query_gen_failed_path(split)
        samples_path = self.cfg.query_gen_samples_path(split)
        stats_path.parent.mkdir(parents=True, exist_ok=True)

        self._copy_table_jsonl(split)

        stats = {
            "split": split,
            "model": self.model,
            "total_tables": len(tables),
            "success_tables": 0,
            "failed_tables": 0,
            "total_queries": 0,
            "self_retrieval_rejected": 0,
            "validation_failures": Counter(),
        }

        query_id = 0
        rng = random.Random(42)

        with open(out_query_path, "w", encoding="utf-8") as fout, \
             open(failed_path, "w", encoding="utf-8") as ffail, \
             open(samples_path, "w", encoding="utf-8") as fsample:

            for idx, table in enumerate(tqdm(tables, desc=f"gen[{split}]", total=len(tables))):
                result = self.generate_for_table(table)

                for f in result["failures"]:
                    key = f.split(":")[0] if ":" in f else f
                    stats["validation_failures"][key] += 1

                if not result["questions"]:
                    stats["failed_tables"] += 1
                    ffail.write(json.dumps({
                        "table_id": table["id"],
                        "sheet_name": table.get("sheet_name", ""),
                        "failures": result["failures"],
                    }, ensure_ascii=False) + "\n")
                    continue

                kept_questions = []
                for q in result["questions"]:
                    if sr_filter is not None and not sr_filter.query_in_top_k(q, table["id"]):
                        stats["self_retrieval_rejected"] += 1
                        continue
                    kept_questions.append(q)

                if not kept_questions:
                    stats["failed_tables"] += 1
                    ffail.write(json.dumps({
                        "table_id": table["id"],
                        "sheet_name": table.get("sheet_name", ""),
                        "failures": result["failures"] + ["all_rejected_by_self_retrieval"],
                    }, ensure_ascii=False) + "\n")
                    continue

                stats["success_tables"] += 1
                for q in kept_questions:
                    entry = {
                        "id": query_id,
                        "question": q,
                        "answer": "",
                        "ground_truth_list": [{"id": table["id"]}],
                        "source_table_id": table["id"],
                        "gen_model": self.model,
                    }
                    fout.write(json.dumps(entry, ensure_ascii=False) + "\n")
                    query_id += 1
                    stats["total_queries"] += 1

                if idx % self.cfg.query_gen_sample_every == 0 or rng.random() < 0.01:
                    fsample.write(json.dumps({
                        "table_id": table["id"],
                        "sheet_name": table.get("sheet_name", ""),
                        "questions": kept_questions,
                    }, ensure_ascii=False) + "\n")

        stats["validation_failures"] = dict(stats["validation_failures"])
        with open(stats_path, "w", encoding="utf-8") as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)

        print(
            f"[{split}] 完成: success={stats['success_tables']}/{stats['total_tables']} "
            f"queries={stats['total_queries']} "
            f"self_retrieval_rejected={stats['self_retrieval_rejected']}"
        )
        print(f"輸出: {out_query_path}")
        print(f"統計: {stats_path}")
        return stats

    def _copy_table_jsonl(self, split: str) -> None:
        """把原始 table.jsonl 複製到新 dataset 資料夾，方便 demo 後整體 swap。"""
        src = self.cfg.table_path(split)
        dst = self.cfg.query_gen_output_path(split).parent / "table.jsonl"
        if dst.exists():
            return
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
