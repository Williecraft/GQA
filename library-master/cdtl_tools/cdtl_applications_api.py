#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中興大學教學發展中心教學計畫申請查詢工具"""

from __future__ import annotations

import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("nchu_cdtl")

# --------------------------------------------------------------------------- #
# 資料載入                                                                      #
# --------------------------------------------------------------------------- #

def _load_data() -> list:
    json_file = Path(__file__).parent.parent / "data" / "cdtl" / "cdtl_applications.json"
    if not json_file.exists():
        raise FileNotFoundError(f"資料檔案不存在: {json_file}")
    with open(json_file, encoding="utf-8") as f:
        return json.load(f)["data"]


PLANS: list = _load_data()

# --------------------------------------------------------------------------- #
# MCP Tools                                                                    #
# --------------------------------------------------------------------------- #

@mcp.tool()
def nchu_cdtl_list_applications(category: str = "") -> str:
    """列出中興大學教學發展中心的教學計畫申請清單。

    適用情境：使用者詢問有哪些教學計畫可以申請、教師/學生有哪些計畫時使用。
    取得清單後，再呼叫 nchu_cdtl_get_application() 查詢特定計畫的詳細資訊與檔案連結。

    參數：
        category: 類別篩選，\"教師計畫\" 或 \"學生計畫\"（留空則回傳全部）

    回傳 JSON 包含：
        - total: 計畫數量
        - plans: 計畫清單，每筆包含 name（計畫名稱）、english_name、category、申請期間、適用對象
    """
    results = PLANS
    if category:
        results = [p for p in results if category in p["category"]]

    summary = []
    for p in results:
        summary.append({
            "name": p["name"],
            "english_name": p["english_name"],
            "category": p["category"],
            "申請期間": p["info"].get("申請期間", ""),
            "適用對象": p["info"].get("適用對象", ""),
        })

    return json.dumps({"total": len(summary), "plans": summary}, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_cdtl_get_application(name: str) -> str:
    """取得特定教學計畫申請的詳細資訊，包含所有說明欄位與檔案下載連結。

    適用情境：使用者想了解某個計畫的申請期間、執行期間、適用對象、注意事項，
    或需要下載徵件說明、申請文件等檔案時使用。

    參數：
        name: 計畫名稱，例如 \"問題導向學習計畫\"、\"教師成長社群計畫\"（支援部分比對）

    回傳 JSON 包含：
        - name: 計畫名稱
        - english_name: 英文名稱
        - category: 類別（教師計畫／學生計畫）
        - info: 說明欄位（申請期間、執行期間、適用對象、注意事項等）
        - files: 可下載的檔案清單（name、url）
        - apply_url: 前往申請的連結
    """
    name_lower = name.lower()
    matches = [p for p in PLANS if name_lower in p["name"].lower() or name_lower in p["english_name"].lower()]

    if not matches:
        return json.dumps({"error": f"找不到符合「{name}」的計畫，請用 nchu_cdtl_list_applications() 確認計畫名稱"}, ensure_ascii=False)
    if len(matches) > 1:
        return json.dumps({
            "error": "符合多個計畫，請提供更精確的名稱",
            "matches": [p["name"] for p in matches],
        }, ensure_ascii=False)

    return json.dumps(matches[0], ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
