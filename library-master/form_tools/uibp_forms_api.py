"""
中興大學校學士學位表單查詢 API

此 API 提供工具幫助學生快速找到校學士學位相關表單文件。
支援關鍵字搜尋功能，並提供所有檔案格式的下載連結。
"""

import json
from pathlib import Path
from typing import Dict, Any
from mcp.server.fastmcp import FastMCP

# 初始化 FastMCP 伺服器
mcp = FastMCP("nchu_uibp_forms")

# 載入表單資料
DATA_FILE = Path(__file__).parent.parent / "data" / "forms" / "uibp_downloads.json"

with open(DATA_FILE, "r", encoding="utf-8") as f:
    forms_data = json.load(f)


@mcp.tool()
def uibp_search_forms(
    keywords: str,
    limit: int = 10
) -> Dict[str, Any]:
    """
    搜尋校學士學位相關表單文件

    使用關鍵字搜尋相關表單，系統會在表單標題中搜尋關鍵字。
    回傳結果包含所有可用的檔案格式下載連結。

    常見表單關鍵字：
    - 申請：校學士學位申請計畫書
    - 畢業：畢業審查表
    - 異動：異動申請單
    - 辦法：修業辦法、設置準則
    - 審查：審查作業要點

    Args:
        keywords: 搜尋關鍵字，可使用空格分隔多個關鍵字
        limit: 最多回傳幾筆結果（1-50，預設 10 筆）

    Returns:
        Dictionary containing search results with form details and download links

    Examples:
        uibp_search_forms("申請")
        uibp_search_forms("畢業審查", limit=5)
        uibp_search_forms("辦法")
    """
    limit = max(1, min(50, limit))
    results = []
    search_terms = keywords.split()

    for form in forms_data["data"]:
        # 搜尋範圍：標題
        searchable_text = form["title"]

        # 檢查是否包含任一關鍵字
        if any(term in searchable_text for term in search_terms):
            results.append(form)

    total_found = len(results)
    limited_results = results[:limit]

    return {
        "query": keywords,
        "results": limited_results,
        "total_found": total_found,
        "returned": len(limited_results)
    }


@mcp.tool()
def uibp_list_forms(limit: int = 20) -> Dict[str, Any]:
    """
    列出所有校學士學位相關表單

    列出所有表單清單，適合瀏覽可用表單。
    每個表單都包含完整的下載連結。

    Args:
        limit: 最多顯示幾筆（1-100，預設 20 筆）

    Returns:
        Dictionary with forms list and metadata

    Examples:
        uibp_list_forms()
        uibp_list_forms(limit=10)
    """
    limit = max(1, min(100, limit))
    forms = forms_data["data"]

    total_count = len(forms)
    limited_forms = forms[:limit]

    return {
        "forms": limited_forms,
        "total": total_count,
        "showing": len(limited_forms),
        "metadata": forms_data["metadata"]
    }


@mcp.tool()
def uibp_get_form_by_title(title: str) -> Dict[str, Any]:
    """
    根據標題取得特定校學士學位表單

    使用表單的完整或部分標題來查找特定表單，並回傳所有下載連結。

    Args:
        title: 表單標題（可以是部分標題）

    Returns:
        Dictionary with matching forms

    Examples:
        uibp_get_form_by_title("校學士學位申請計畫書")
        uibp_get_form_by_title("畢業審查")
        uibp_get_form_by_title("異動申請")
    """
    matches = [f for f in forms_data["data"] if title in f["title"]]

    return {
        "query": title,
        "results": matches,
        "total_found": len(matches)
    }


@mcp.tool()
def uibp_forms_stats() -> Dict[str, Any]:
    """
    顯示校學士學位表單統計資訊

    Returns:
        Dictionary with statistics about UIBP forms
    """
    # 統計各檔案類型數量
    file_type_stats = {}
    for form in forms_data["data"]:
        for file in form["files"]:
            file_type = file["type"]
            file_type_stats[file_type] = file_type_stats.get(file_type, 0) + 1

    # 按數量排序
    sorted_stats = dict(sorted(file_type_stats.items(), key=lambda x: x[1], reverse=True))

    return {
        "total_forms": forms_data["metadata"]["total_count"],
        "last_updated": forms_data["metadata"]["last_updated"],
        "data_source": forms_data["metadata"]["data_source"],
        "file_type_stats": sorted_stats
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
