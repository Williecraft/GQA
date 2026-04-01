"""
中興大學教務處 SOP 標準作業流程查詢 API

此 API 提供工具幫助學生和教職員快速找到所需的教務處標準作業流程文件。
支援關鍵字搜尋、單位篩選等功能，並提供所有檔案格式的下載連結。
"""

import json
from pathlib import Path
from typing import Dict, Any
from mcp.server.fastmcp import FastMCP

# 初始化 FastMCP 伺服器
mcp = FastMCP("nchu_oaa_sop")

# 載入 SOP 資料
DATA_FILE = Path(__file__).parent.parent / "data" / "sop" / "oaa_sop.json"

with open(DATA_FILE, "r", encoding="utf-8") as f:
    sop_data = json.load(f)


@mcp.tool()
def oaa_search_sop(
    keywords: str,
    department: str = "",
    limit: int = 10
) -> Dict[str, Any]:
    """
    搜尋教務處 SOP 標準作業流程文件

    使用關鍵字搜尋相關 SOP，系統會在 SOP 標題和說明中搜尋關鍵字。
    回傳結果包含所有可用的檔案格式下載連結。

    常見單位：
    - 教務長室：綜合性流程、名譽博士、隨班附讀等
    - 註冊組：註冊、休退轉學、復學、逕讀博士班、輔系雙主修等
    - 課務組：課程規劃、選課、開課、教室借用、校際選課、鐘點等
    - 招生組：學士班、碩士班、博士班招生作業流程
    - 教發中心：教師獎勵、教學助理 TA、教師諮詢、傳習團隊等
    - 通識中心：通識課程開設、選課、演講、自主學習等
    - 雙語中心：英語課程、EMI、全英語修課等

    常見流程關鍵字：
    - 學籍：註冊、休學、退學、轉學、復學、輔系、雙主修、學分學程
    - 選課：選課流程、加退選、權限加退選、校際選課
    - 課程：課程規劃、開設課程、課程異動、遠距教學
    - 招生：學士班、碩士班、博士班、逕讀博士
    - 教學：教師獎勵、教學助理、TA、諮詢輔導、傳習團隊
    - 通識：通識課程、演講、惠蓀講座、自主學習
    - 教務：時程表、鐘點、教室借用

    Args:
        keywords: 搜尋關鍵字，可使用空格分隔多個關鍵字
        department: 單位篩選（選填），如「註冊組」「課務組」等
        limit: 最多回傳幾筆結果（1-50，預設 10 筆）

    Returns:
        Dictionary containing search results with SOP details and download links

    Examples:
        oaa_search_sop("選課流程", "課務組")
        oaa_search_sop("休學", "註冊組", limit=5)
        oaa_search_sop("教學助理")
    """
    limit = max(1, min(50, limit))
    results = []
    search_terms = keywords.split()

    for sop in sop_data["data"]:
        # 如果指定了單位，先檢查單位是否匹配
        if department and department not in sop["department"]:
            continue

        # 搜尋範圍：標題和說明
        searchable_text = f"{sop['title']} {sop.get('description', '')}"

        # 檢查是否包含任一關鍵字
        if any(term in searchable_text for term in search_terms):
            results.append(sop)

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
def oaa_list_sop(department: str = "", limit: int = 20) -> Dict[str, Any]:
    """
    列出教務處 SOP 標準作業流程（可依單位篩選）

    列出所有或特定單位的 SOP 清單，適合瀏覽可用流程文件。
    每個 SOP 都包含完整的下載連結。

    Args:
        department: 單位篩選（選填），如「註冊組」「課務組」等
        limit: 最多顯示幾筆（1-100，預設 20 筆）

    Returns:
        Dictionary with SOP list and metadata

    Examples:
        oaa_list_sop("註冊組")
        oaa_list_sop("課務組", limit=10)
        oaa_list_sop()
    """
    limit = max(1, min(100, limit))
    sops = sop_data["data"]

    # 如果指定了單位，進行篩選
    if department:
        sops = [s for s in sops if department in s["department"]]

    total_count = len(sops)
    limited_sops = sops[:limit]

    return {
        "department": department if department else "all",
        "sops": limited_sops,
        "total": total_count,
        "showing": len(limited_sops),
        "metadata": sop_data["metadata"]
    }


@mcp.tool()
def oaa_get_sop_by_title(title: str) -> Dict[str, Any]:
    """
    根據標題取得特定 SOP 標準作業流程

    使用 SOP 的完整或部分標題來查找特定流程文件，並回傳所有下載連結。

    Args:
        title: SOP 標題（可以是部分標題）

    Returns:
        Dictionary with matching SOPs

    Examples:
        oaa_get_sop_by_title("P3-01課程規劃流程圖")
        oaa_get_sop_by_title("選課流程")
        oaa_get_sop_by_title("註冊作業")
    """
    matches = [s for s in sop_data["data"] if title in s["title"]]

    return {
        "query": title,
        "results": matches,
        "total_found": len(matches)
    }


@mcp.tool()
def oaa_sop_stats() -> Dict[str, Any]:
    """
    顯示教務處 SOP 標準作業流程統計資訊

    Returns:
        Dictionary with statistics about SOPs by department
    """
    # 統計各單位 SOP 數量
    dept_stats = {}
    for sop in sop_data["data"]:
        dept = sop["department"]
        dept_stats[dept] = dept_stats.get(dept, 0) + 1

    # 按數量排序
    sorted_stats = dict(sorted(dept_stats.items(), key=lambda x: x[1], reverse=True))

    return {
        "total_sops": sop_data["metadata"]["total_count"],
        "last_updated": sop_data["metadata"]["last_updated"],
        "data_source": sop_data["metadata"]["data_source"],
        "department_stats": sorted_stats
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
