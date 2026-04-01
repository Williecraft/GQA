"""
中興大學教務處表單查詢 API

此 API 提供工具幫助學生和教職員快速找到所需的教務處相關表單文件。
支援關鍵字搜尋、單位篩選等功能，並提供所有檔案格式的下載連結。
"""

import json
from pathlib import Path
from typing import Dict, Any
from mcp.server.fastmcp import FastMCP

# 初始化 FastMCP 伺服器
mcp = FastMCP("nchu_oaa_forms")

# 載入表單資料
DATA_FILE = Path(__file__).parent.parent / "data" / "forms" / "oaa_forms.json"

with open(DATA_FILE, "r", encoding="utf-8") as f:
    forms_data = json.load(f)


@mcp.tool()
def oaa_search_forms(
    keywords: str,
    department: str = "",
    limit: int = 10
) -> Dict[str, Any]:
    """
    搜尋教務處表單文件

    使用關鍵字搜尋相關表單，系統會在表單標題和說明中搜尋關鍵字。
    回傳結果包含所有可用的檔案格式下載連結。

    常見單位：
    - 教務長室：教務會議、綜合業務相關表單
    - 註冊組：學籍、成績、休學、退學、雙主修、輔系、畢業、論文考試等
    - 課務組：選課、開課、課程大綱、遠距教學、教室借用等
    - 招生組：各類招生考試相關表單
    - 教發中心：教學助理、教學計畫、磨課師等
    - 通識中心：通識課程、自主學習、實作專題等
    - 雙語中心：EMI、雙語教學相關

    常見表單關鍵字：
    - 學籍：休學、復學、退學、轉系、雙主修、輔系、學分學程
    - 論文：論文考試、學位考試、博士、碩士
    - 課程：開課、停開、課程大綱、遠距教學、數位學習
    - 成績：成績更正、學分抵免
    - 教學：教學助理、教學評量、教學計畫
    - 通識：自主學習、實作專題、微型課程

    Args:
        keywords: 搜尋關鍵字，可使用空格分隔多個關鍵字
        department: 單位篩選（選填），如「註冊組」「課務組」等
        limit: 最多回傳幾筆結果（1-50，預設 10 筆）

    Returns:
        Dictionary containing search results with form details and download links

    Examples:
        oaa_search_forms("論文考試", "註冊組")
        oaa_search_forms("遠距教學", "課務組", limit=5)
        oaa_search_forms("自主學習")
    """
    limit = max(1, min(50, limit))
    results = []
    search_terms = keywords.split()

    for form in forms_data["data"]:
        # 如果指定了單位，先檢查單位是否匹配
        if department and department not in form["department"]:
            continue

        # 搜尋範圍：標題和說明
        searchable_text = f"{form['title']} {form.get('description', '')}"

        # 檢查是否包含任一關鍵字
        if any(term in searchable_text for term in search_terms):
            results.append(form)

    total_found = len(results)
    limited_results = results[:limit]

    return {
        "query": keywords,
        "department": department if department else "all",
        "results": limited_results,
        "total_found": total_found,
        "returned": len(limited_results)
    }


@mcp.tool()
def oaa_list_forms(department: str = "", limit: int = 20) -> Dict[str, Any]:
    """
    列出教務處表單（可依單位篩選）

    列出所有或特定單位的表單清單，適合瀏覽可用表單。
    每個表單都包含完整的下載連結。

    Args:
        department: 單位篩選（選填），如「註冊組」「課務組」等
        limit: 最多顯示幾筆（1-100，預設 20 筆）

    Returns:
        Dictionary with forms list and metadata

    Examples:
        oaa_list_forms("註冊組")
        oaa_list_forms("課務組", limit=10)
        oaa_list_forms()
    """
    limit = max(1, min(100, limit))
    forms = forms_data["data"]

    # 如果指定了單位，進行篩選
    if department:
        forms = [f for f in forms if department in f["department"]]

    total_count = len(forms)
    limited_forms = forms[:limit]

    return {
        "department": department if department else "all",
        "forms": limited_forms,
        "total": total_count,
        "showing": len(limited_forms),
        "metadata": forms_data["metadata"]
    }


@mcp.tool()
def oaa_get_form_by_title(title: str) -> Dict[str, Any]:
    """
    根據標題取得特定表單

    使用表單的完整或部分標題來查找特定表單，並回傳所有下載連結。

    Args:
        title: 表單標題（可以是部分標題）

    Returns:
        Dictionary with matching forms

    Examples:
        oaa_get_form_by_title("F2-55博士論文考試結果通知書")
        oaa_get_form_by_title("遠距教學")
    """
    matches = [f for f in forms_data["data"] if title in f["title"]]

    return {
        "query": title,
        "results": matches,
        "total_found": len(matches)
    }


@mcp.tool()
def oaa_forms_stats() -> Dict[str, Any]:
    """
    顯示教務處表單統計資訊

    Returns:
        Dictionary with statistics about forms by department
    """
    # 統計各單位表單數量
    dept_stats = {}
    for form in forms_data["data"]:
        dept = form["department"]
        dept_stats[dept] = dept_stats.get(dept, 0) + 1

    # 按數量排序
    sorted_stats = dict(sorted(dept_stats.items(), key=lambda x: x[1], reverse=True))

    return {
        "total_forms": forms_data["metadata"]["total_count"],
        "last_updated": forms_data["metadata"]["last_updated"],
        "data_source": forms_data["metadata"]["data_source"],
        "department_stats": sorted_stats
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
