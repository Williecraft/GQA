"""
中興大學學習規劃諮詢服務查詢 API

此 API 提供工具幫助學生了解學習規劃諮詢服務的介紹、預約方式、諮詢證明等資訊。
"""

import json
from pathlib import Path
from typing import Dict, Any

from mcp.server.fastmcp import FastMCP

# 初始化 FastMCP 伺服器
mcp = FastMCP("nchu_academic_advising_consultation")

# 載入資料
DATA_FILE = Path(__file__).parent.parent / "data" / "uibp" / "academic_advising_consultation.json"

with open(DATA_FILE, "r", encoding="utf-8") as f:
    raw_data = json.load(f)

# 取得主要資料
_metadata = raw_data.get("metadata", {})
_data = raw_data.get("data", [{}])[0]


@mcp.tool()
def nchu_academic_advising_get_all() -> Dict[str, Any]:
    """
    取得學習規劃諮詢服務完整資訊

    回傳學習規劃諮詢服務的所有資訊，包含服務介紹、預約方式、諮詢證明等。
    適合回答「學習規劃諮詢是什麼」、「學習規劃諮詢服務」等問題。

    Returns:
        Dictionary with full academic advising consultation information

    Examples:
        nchu_academic_advising_get_all()
    """
    return {
        "content": _data,
        "metadata": {
            "last_updated": _metadata.get("last_updated", ""),
            "data_source": _metadata.get("data_source", "")
        }
    }


@mcp.tool()
def nchu_academic_advising_about() -> Dict[str, Any]:
    """
    取得「關於學習規劃諮詢」的說明

    回傳學習規劃諮詢服務的介紹，包含「我們是誰」與「我們能幫你什麼」。
    適合回答「學習規劃諮詢是什麼」、「學習規劃師是誰」等問題。

    Returns:
        Dictionary with about information

    Examples:
        nchu_academic_advising_about()
    """
    about = _data.get("關於學習規劃諮詢", {})
    return {
        "topic": "關於學習規劃諮詢",
        "content": about
    }


@mcp.tool()
def nchu_academic_advising_how_to_book() -> Dict[str, Any]:
    """
    取得學習規劃諮詢預約方式

    回傳如何預約學習規劃諮詢服務的資訊，包含流程圖片與預約連結。
    適合回答「怎麼預約學習規劃諮詢」、「諮詢預約」等問題。

    Returns:
        Dictionary with booking information including cover_url and booking link

    Examples:
        nchu_academic_advising_how_to_book()
    """
    booking = _data.get("如何預約學習規劃諮詢服務", {})
    result = {"topic": "如何預約學習規劃諮詢服務"}

    flow_image = booking.get("流程圖片", "")
    if flow_image:
        result["cover_url"] = flow_image

    booking_link = booking.get("預約連結", {})
    if booking_link:
        result["booking_url"] = booking_link.get("url", "")
        result["booking_label"] = booking_link.get("label", "")

    return result


@mcp.tool()
def nchu_academic_advising_certificate() -> Dict[str, Any]:
    """
    取得學習規劃諮詢證明開立方式

    回傳如何開立學習規劃諮詢證明的說明。
    適合回答「諮詢證明怎麼開」、「學習規劃諮詢證明」等問題。

    Returns:
        Dictionary with certificate information

    Examples:
        nchu_academic_advising_certificate()
    """
    certificate = _data.get("如何開立學習規劃諮詢證明", "")
    return {
        "topic": "如何開立學習規劃諮詢證明",
        "content": certificate
    }


@mcp.tool()
def nchu_academic_advising_services() -> Dict[str, Any]:
    """
    取得學習規劃諮詢服務內容

    回傳學習規劃諮詢服務的詳細內容，包含專任學習規劃師諮詢與學習規劃導師制度。
    適合回答「學習規劃師諮詢」、「學習規劃導師」、「導師名單」等問題。

    Returns:
        Dictionary with service details

    Examples:
        nchu_academic_advising_services()
    """
    services = _data.get("關於學習規劃諮詢服務", {})
    return {
        "topic": "關於學習規劃諮詢服務",
        "content": services
    }


@mcp.tool()
def nchu_academic_advising_more_info() -> Dict[str, Any]:
    """
    取得學習規劃諮詢服務更多資訊連結

    回傳學習規劃諮詢服務的官方網頁連結。
    適合回答「學習規劃諮詢網頁」、「更多資訊」等問題。

    Returns:
        Dictionary with more info link

    Examples:
        nchu_academic_advising_more_info()
    """
    more_info = _data.get("更多資訊請見學習規劃諮詢網頁", {})
    return {
        "topic": "更多資訊請見學習規劃諮詢網頁",
        "url": more_info.get("url", ""),
        "label": more_info.get("label", "")
    }


@mcp.tool()
def nchu_academic_advising_search(keyword: str) -> Dict[str, Any]:
    """
    根據關鍵字搜尋學習規劃諮詢相關資訊

    根據提供的關鍵字搜尋相關主題，回傳匹配的內容。

    Args:
        keyword: 搜尋關鍵字（如：「預約」、「諮詢」、「導師」、「證明」）

    Returns:
        Dictionary with matching results

    Examples:
        nchu_academic_advising_search("預約")  # 查詢預約相關資訊
        nchu_academic_advising_search("導師")  # 查詢導師制度
        nchu_academic_advising_search("證明")  # 查詢諮詢證明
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
