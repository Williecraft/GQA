#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FastMCP tool for querying NCHU domain module (領域模組) courses and regulations.

領域模組是中興大學提供給學生跨系修習的課程組合，每組模組由 4~5 門課、12~15 學分組成，
修滿後可取得領域模組證明書。
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("nchu_module_course")

# --------------------------------------------------------------------------- #
# 資料載入                                                                      #
# --------------------------------------------------------------------------- #

def _load_data() -> dict:
    json_file = Path(__file__).parent.parent / "data" / "modules" / "domain_modules.json"
    if not json_file.exists():
        raise FileNotFoundError(f"領域模組資料檔案不存在: {json_file}")
    with open(json_file, encoding="utf-8") as f:
        return json.load(f)


_RAW = _load_data()
MODULES: dict[str, dict] = _RAW["data"]
RULES: dict = _RAW["rules"]
META: dict = _RAW["metadata"]


# --------------------------------------------------------------------------- #
# 內部工具函式                                                                   #
# --------------------------------------------------------------------------- #

def _module_summary(key: str, m: dict) -> dict:
    """回傳模組的摘要資訊（不含完整架構計畫與課程列表）。"""
    bi = m.get("基本資訊", {})
    cert = m.get("模組總表", {}).get("認證要求", {})
    return {
        "key": key,
        "模組名稱": bi.get("中文", ""),
        "模組英文名稱": bi.get("英文", ""),
        "模組代碼": bi.get("模組代碼", ""),
        "學院": bi.get("學院", ""),
        "主責教學單位": bi.get("主責教學單位", ""),
        "召集人": bi.get("召集人", {}),
        "施行時間": bi.get("領域模組預計開始施行時間", ""),
        "認證要求": cert,
        "超連結": m.get("超連結", ""),
    }


def _matches_keyword(m: dict, keyword: str) -> bool:
    """判斷模組是否符合關鍵字（不區分大小寫）。"""
    kw = keyword.lower()
    bi = m.get("基本資訊", {})
    plan = m.get("架構計畫", {})
    courses = m.get("模組總表", {}).get("課程規劃內容", [])

    targets = [
        bi.get("中文", ""),
        bi.get("英文", ""),
        bi.get("主責教學單位", ""),
        bi.get("學院", ""),
        plan.get("學習目標與 預期學習效益", ""),
        plan.get("修課指引", ""),
    ]
    targets += [c.get("課程名稱_中文", "") for c in courses]
    targets += [c.get("課程名稱_英文", "") for c in courses]

    return any(kw in t.lower() for t in targets if t)


# --------------------------------------------------------------------------- #
# MCP Tools                                                                    #
# --------------------------------------------------------------------------- #

@mcp.tool()
def nchu_module_course_get_rules() -> str:
    """取得中興大學領域模組實施要點（L3-28）的完整條文內容。

    適用情境：使用者詢問領域模組的申請程序、修課規定、學分認定或證明書核發等法規問題時使用。

    回傳 JSON 包含：
        - title: 法規名稱
        - description: 通過日期與會議資訊
        - pdf_url: 官方 PDF 下載連結
        - articles: 各條條文，key 為條號（"1"~"6"），value 為條文全文
        - full_text: 所有條文串接的完整全文
    """
    return json.dumps({
        "title": RULES.get("title", ""),
        "description": RULES.get("description", ""),
        "pdf_url": RULES.get("pdf_url", ""),
        "articles": RULES.get("articles", {}),
        "full_text": RULES.get("full_text", ""),
    }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_module_course_list_by_college(college: str) -> str:
    """列出指定學院底下所有的領域模組課程。

    可先呼叫 nchu_module_course_list_colleges() 取得可用的學院名稱。
    回傳的每筆資料包含 key，可直接傳入 nchu_module_course_get_detail() 或 nchu_module_course_get_courses()。

    可用學院：文學院、農資學院、理學院、工學院、生命科學院、獸醫學院、管理學院、法政學院、電機資訊學院

    參數：
        college: 學院名稱，例如 "工學院"、"文學院"

    回傳 JSON 包含：
        - college: 查詢的學院名稱
        - total: 該學院的模組課程數量
        - modules: 模組摘要列表，每筆包含 key、模組名稱、模組代碼、主責教學單位、施行時間、認證要求、超連結
    """
    matched = [
        _module_summary(k, m)
        for k, m in MODULES.items()
        if m.get("基本資訊", {}).get("學院", "") == college
    ]
    return json.dumps({
        "college": college,
        "total": len(matched),
        "modules": matched,
    }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_module_course_list_by_department(department: str) -> str:
    """列出指定系所負責的所有領域模組課程，支援部分名稱比對。

    回傳的每筆資料包含 key，可直接傳入 nchu_module_course_get_detail() 或 nchu_module_course_get_courses()。

    參數：
        department: 系所名稱（支援部分比對），例如 "機械系"、"歷史學系"、"資訊工程"

    回傳 JSON 包含：
        - department: 查詢的系所名稱
        - total: 符合的模組課程數量
        - modules: 模組摘要列表，每筆包含 key、模組名稱、模組代碼、學院、主責教學單位、施行時間、認證要求、超連結
    """
    _SUFFIXES = ["工程學系", "學系", "工程系", "學院", "系所", "系"]

    def _normalize(s: str) -> str:
        for suffix in _SUFFIXES:
            if s.endswith(suffix):
                return s[: -len(suffix)]
        return s

    norm_query = _normalize(department)
    matched = [
        _module_summary(k, m)
        for k, m in MODULES.items()
        if norm_query in _normalize(m.get("基本資訊", {}).get("主責教學單位", ""))
    ]
    return json.dumps({
        "department": department,
        "total": len(matched),
        "modules": matched,
    }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_module_course_search(keyword: str, limit: int = 20) -> str:
    """以關鍵字搜尋中興大學領域模組課程。

    搜尋範圍涵蓋：模組名稱（中／英文）、主責系所、學院、學習目標、修課指引，
    以及模組內所有課程名稱（中／英文）。
    回傳的每筆資料包含 key，可直接傳入 nchu_module_course_get_detail() 或 nchu_module_course_get_courses()。

    參數：
        keyword: 搜尋關鍵字（中文或英文），例如 "機器學習"、"永續"、"digital"
        limit: 最多回傳筆數（預設 20）

    回傳 JSON 包含：
        - keyword: 查詢關鍵字
        - total: 符合的模組課程數量
        - modules: 模組摘要列表，每筆包含 key、模組名稱、模組代碼、學院、主責教學單位、施行時間、認證要求、超連結
    """
    matched = [
        _module_summary(k, m)
        for k, m in MODULES.items()
        if _matches_keyword(m, keyword)
    ][:limit]
    return json.dumps({
        "keyword": keyword,
        "total": len(matched),
        "modules": matched,
    }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_module_course_get_detail(key: str) -> str:
    """取得指定領域模組的完整介紹資訊，包含學習目標、課程架構與修課指引。

    適用情境：使用者想了解某模組「是什麼、學什麼、怎麼修」時使用。
    若只需要課程清單與認證學分，請改用 nchu_module_course_get_courses()。

    key 可由 nchu_module_course_search()、nchu_module_course_list_by_college()
    或 nchu_module_course_list_by_department() 取得。
    支援部分比對，建議直接使用模組代碼（如 "U11-A01"）最為簡短可靠。

    參數：
        key: 模組的完整或部分 key，例如 "U11-A01" 或 "中國文學系_U11-A01_敘事力應用"

    回傳 JSON 包含：
        - 基本資訊: 模組名稱（中／英）、模組代碼、學院、主責教學單位、召集人、施行時間
        - 架構計畫: 學習目標、課程架構圖、修課指引
        - 模組總表: 課程規劃內容（含規劃要點）、認證要求
        - 超連結: 官網頁面連結
        找不到時回傳 error 物件，多筆符合時回傳候選列表。
    """
    module = MODULES.get(key)
    if not module:
        candidates = [k for k in MODULES if key in k]
        if len(candidates) == 1:
            module = MODULES[candidates[0]]
            key = candidates[0]
        elif len(candidates) > 1:
            return json.dumps({
                "error": "找不到完全符合的模組，找到多個相似結果",
                "candidates": candidates,
            }, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "error": f"找不到模組: {key}",
                "hint": "請使用 nchu_module_course_search() 或 nchu_module_course_list_by_college() 取得正確的 key",
            }, ensure_ascii=False, indent=2)

    return json.dumps({"key": key, **module}, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_module_course_get_courses(key: str) -> str:
    """取得指定領域模組的課程清單，以及取得認證所需的修課門數與學分數。

    適用情境：使用者想知道某模組「要修哪些課、修幾學分才能取得證明書」時使用。
    若需要學習目標或修課指引等介紹資訊，請改用 nchu_module_course_get_detail()。

    key 可由 nchu_module_course_search()、nchu_module_course_list_by_college()
    或 nchu_module_course_list_by_department() 取得。

    參數：
        key: 模組的完整 key 字串，例如 "中國文學系_U11-A01_敘事力應用"

    回傳 JSON 包含：
        - 模組名稱: 模組中文名稱
        - 課程規劃內容: 課程列表，每筆包含課程名稱（中／英）、規劃要點、開課單位、備註
        - 認證要求: 取得模組認證所需修習的總課程數與總學分數
        - 規劃要點說明: 各欄位代碼的對照說明
    """
    module = MODULES.get(key)
    if not module:
        return json.dumps({"error": f"找不到模組: {key}"}, ensure_ascii=False, indent=2)

    table = module.get("模組總表", {})
    return json.dumps({
        "key": key,
        "模組名稱": module.get("基本資訊", {}).get("中文", ""),
        "課程規劃內容": table.get("課程規劃內容", []),
        "認證要求": table.get("認證要求", {}),
        "規劃要點說明": META.get("規劃要點說明", {}),
    }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_module_course_list_colleges() -> str:
    """列出中興大學所有提供領域模組課程的學院，以及各學院的模組數量。

    這是探索領域模組的入口工具，先用此工具了解有哪些學院，
    再呼叫 nchu_module_course_list_by_college() 取得特定學院的模組列表。

    回傳 JSON 包含：
        - total_modules: 全校領域模組課程總數
        - colleges: 各學院名稱與模組數量，依數量由多到少排列
    """
    counts: Counter = Counter(
        m.get("基本資訊", {}).get("學院", "未知")
        for m in MODULES.values()
    )
    return json.dumps({
        "total_modules": len(MODULES),
        "colleges": [
            {"學院": college, "模組數量": count}
            for college, count in sorted(counts.items(), key=lambda x: -x[1])
        ],
    }, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
