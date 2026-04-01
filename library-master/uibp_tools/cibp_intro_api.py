"""
中興大學院學士介紹查詢 API

此 API 提供工具幫助學生了解院學士（College Interdisciplinary Bachelor Program）的基本介紹，
包含整合院內課程、雙主修形式、畢業學分、學位畢業學分組成、各學院修讀規定等資訊。
"""

import json
from pathlib import Path
from typing import Dict, Any

from mcp.server.fastmcp import FastMCP

# 初始化 FastMCP 伺服器
mcp = FastMCP("nchu_cibp_intro")

# 載入資料
DATA_FILE = Path(__file__).parent.parent / "data" / "uibp" / "cibp_intro.json"

with open(DATA_FILE, "r", encoding="utf-8") as f:
    raw_data = json.load(f)

# 取得主要資料
_metadata = raw_data.get("metadata", {})
_data = raw_data.get("data", [{}])[0]


@mcp.tool()
def nchu_cibp_get_all() -> Dict[str, Any]:
    """
    取得院學士完整介紹資訊

    回傳院學士的所有介紹內容，包含整合院內課程、雙主修形式、畢業學分、學位畢業學分組成、各學院修讀規定。
    適合回答「院學士是什麼」、「院學士介紹」等問題。

    Returns:
        Dictionary with full CIBP introduction information

    Examples:
        nchu_cibp_get_all()
    """
    return {
        "content": _data,
        "metadata": {
            "last_updated": _metadata.get("last_updated", ""),
            "data_source": _metadata.get("data_source", "")
        }
    }


@mcp.tool()
def nchu_cibp_integrated_courses() -> Dict[str, Any]:
    """
    取得「整合院內課程」的說明

    回傳院學士如何整合院內課程（主題/領域）的說明與圖片。
    適合回答「院學士課程」、「院內課程整合」、「跨領域課程」等問題。

    Returns:
        Dictionary with integrated courses information and cover_url

    Examples:
        nchu_cibp_integrated_courses()
    """
    section = _data.get("整合院內課程", {})
    result = {
        "topic": "整合院內課程（主題/領域）",
        "content": section.get("說明", ""),
    }
    cover = section.get("圖片", {}).get("desktop", "")
    if cover:
        result["cover_url"] = cover
    return result


@mcp.tool()
def nchu_cibp_dual_major() -> Dict[str, Any]:
    """
    取得「以雙主修形式修讀」的說明

    回傳院學士以雙主修形式修讀的申請方式與圖片。
    適合回答「院學士怎麼申請」、「雙主修」、「院學士申請時間」等問題。

    Returns:
        Dictionary with dual major information and cover_url

    Examples:
        nchu_cibp_dual_major()
    """
    section = _data.get("以雙主修形式修讀", {})
    result = {
        "topic": "以雙主修形式修讀",
        "content": section.get("說明", ""),
    }
    cover = section.get("圖片", {}).get("desktop", "")
    if cover:
        result["cover_url"] = cover
    return result


@mcp.tool()
def nchu_cibp_graduation_credits() -> Dict[str, Any]:
    """
    取得「畢業學分至少128學分」的說明

    回傳院學士畢業學分要求與三種畢業路徑（雙學位、院學士學位、原學系學位）的圖片。
    適合回答「院學士畢業學分」、「院學士128學分」、「院學士畢業方式」、「雙學位」等問題。

    Returns:
        Dictionary with graduation credit paths and cover_url

    Examples:
        nchu_cibp_graduation_credits()
    """
    section = _data.get("畢業學分至少128學分", {})
    result = {
        "topic": "畢業學分至少128學分",
        "content": section.get("說明", []),
    }
    cover = section.get("圖片", {}).get("desktop", "")
    if cover:
        result["cover_url"] = cover
    return result


@mcp.tool()
def nchu_cibp_degree_credits() -> Dict[str, Any]:
    """
    取得「院學士學位畢業學分」組成說明

    回傳院學士學位畢業學分的組成（校共同必修及通識科目、院指定必修科目、領域模組、選修科目）與圖片。
    適合回答「院學士學分組成」、「院學士要修什麼」、「領域模組」、「院指定必修」等問題。

    Returns:
        Dictionary with degree credit composition and cover_url

    Examples:
        nchu_cibp_degree_credits()
    """
    section = _data.get("院學士學位畢業學分", {})
    result = {
        "topic": "院學士學位畢業學分",
        "content": section.get("說明", {}),
    }
    cover = section.get("圖片", {}).get("desktop", "")
    if cover:
        result["cover_url"] = cover
    return result


@mcp.tool()
def nchu_cibp_college_requirements() -> Dict[str, Any]:
    """
    取得各學院院學士修讀規定

    回傳各學院（農資院、理學院、管理學院、工學院、文學院）的院學士修讀規定 QR code 圖片連結。
    適合回答「各學院院學士規定」、「農資院院學士」、「理學院院學士」、「工學院院學士」等問題。

    Returns:
        Dictionary with college-specific requirement QR codes

    Examples:
        nchu_cibp_college_requirements()
    """
    colleges = _data.get("參照各學院院學士修讀規定", [])
    return {
        "topic": "參照各學院院學士修讀規定",
        "colleges": colleges,
        "total_colleges": len(colleges)
    }


@mcp.tool()
def nchu_cibp_search(keyword: str) -> Dict[str, Any]:
    """
    根據關鍵字搜尋院學士介紹相關資訊

    根據提供的關鍵字搜尋相關主題，回傳匹配的內容。

    Args:
        keyword: 搜尋關鍵字（如：「課程」、「雙主修」、「學分」、「畢業」、「農資院」）

    Returns:
        Dictionary with matching results

    Examples:
        nchu_cibp_search("課程")    # 查詢課程相關
        nchu_cibp_search("雙主修")  # 查詢雙主修相關
        nchu_cibp_search("學分")    # 查詢學分相關
        nchu_cibp_search("農資院")  # 查詢特定學院
    """
    results = []

    for key, value in _data.items():
        if keyword.lower() in key.lower() or _search_in_value(value, keyword):
            results.append({"topic": key, "content": value})

    if not results:
        return {
            "error": f"找不到包含「{keyword}」的相關資訊",
            "available_topics": list(_data.keys())
        }

    return {
        "keyword": keyword,
        "results": results,
        "total_matches": len(results)
    }


def _search_in_value(value: Any, keyword: str) -> bool:
    """遞迴搜尋值中是否包含關鍵字"""
    if isinstance(value, str):
        return keyword.lower() in value.lower()
    elif isinstance(value, dict):
        return any(_search_in_value(v, keyword) for v in value.values())
    elif isinstance(value, list):
        return any(_search_in_value(item, keyword) for item in value)
    return False


if __name__ == "__main__":
    mcp.run(transport="stdio")
