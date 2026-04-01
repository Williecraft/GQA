"""
中興大學校學士簡介查詢 API

此 API 提供工具幫助學生了解校學士學位的基本介紹、優勢、申請資格等資訊。
"""

import json
from pathlib import Path
from typing import Dict, Any, List

from mcp.server.fastmcp import FastMCP

# 初始化 FastMCP 伺服器
mcp = FastMCP("nchu_uibp_introduction")

# 載入簡介資料
DATA_FILE = Path(__file__).parent.parent / "data" / "uibp" / "uibp_introduction.json"

with open(DATA_FILE, "r", encoding="utf-8") as f:
    intro_data = json.load(f)

# 取得主要資料
_metadata = intro_data.get("metadata", {})
_content = intro_data.get("content", {})
_images = intro_data.get("images", [])


@mcp.tool()
def nchu_uibp_get_introduction() -> Dict[str, Any]:
    """
    取得校學士完整簡介資訊

    回傳校學士學位的完整介紹，包含所有主題說明。
    適合回答「校學士是什麼」、「校學士簡介」等問題。

    Returns:
        Dictionary with full introduction information

    Examples:
        nchu_uibp_get_introduction()
    """
    return {
        "content": _content,
        "metadata": {
            "dataset_name": _metadata.get("dataset_name", ""),
            "institution": _metadata.get("institution", ""),
            "department": _metadata.get("department", ""),
            "scraped_date": _metadata.get("scraped_date", "")
        }
    }


def _is_image_url(text: str) -> bool:
    """檢查文字是否為圖片 URL"""
    if not text or not isinstance(text, str):
        return False
    text = text.strip().lower()
    image_extensions = ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.svg')
    return text.startswith(('http://', 'https://')) and any(text.endswith(ext) or f"{ext}?" in text for ext in image_extensions)


@mcp.tool()
def nchu_uibp_get_topic(topic_keyword: str) -> Dict[str, Any]:
    """
    根據關鍵字查詢校學士特定主題資訊

    根據提供的關鍵字搜尋相關主題，回傳匹配的內容。
    如果內容是圖片，會在 cover_url 欄位提供圖片網址。

    Args:
        topic_keyword: 搜尋關鍵字（如：「是什麼」、「為什麼」、「優勢」、「申請」、「未來」）

    Returns:
        Dictionary with matching topics and content (cover_url for images)

    Examples:
        nchu_uibp_get_topic("是什麼")  # 查詢校學士是什麼
        nchu_uibp_get_topic("申請")    # 查詢誰可以申請
        nchu_uibp_get_topic("優勢")    # 查詢校學士優勢（會顯示圖片）
    """
    results = []

    for topic, content in _content.items():
        if topic_keyword.lower() in topic.lower():
            item = {"topic": topic}

            if _is_image_url(content):
                # 內容是圖片 URL，使用 cover_url 欄位
                item["cover_url"] = content
                item["content"] = "（請參考圖片說明）"
            else:
                item["content"] = content

            results.append(item)

    if not results:
        return {
            "error": f"找不到包含「{topic_keyword}」的主題",
            "available_topics": list(_content.keys())
        }

    return {
        "keyword": topic_keyword,
        "results": results,
        "total_matches": len(results)
    }


@mcp.tool()
def nchu_uibp_list_topics() -> Dict[str, Any]:
    """
    列出校學士簡介所有主題

    快速列出所有可查詢的主題，方便了解有哪些資訊可以查詢。

    Returns:
        Dictionary with all available topics

    Examples:
        nchu_uibp_list_topics()
    """
    return {
        "topics": list(_content.keys()),
        "total_topics": len(_content)
    }


@mcp.tool()
def nchu_uibp_what_is() -> Dict[str, Any]:
    """
    取得「校學士是什麼」的說明

    快速回答「校學士是什麼」的問題。

    Returns:
        Dictionary with explanation of what UIBP is

    Examples:
        nchu_uibp_what_is()
    """
    topic_key = "What?校學士是什麼？"
    return {
        "topic": topic_key,
        "content": _content.get(topic_key, ""),
        "sources": _metadata.get("sources", [])
    }


@mcp.tool()
def nchu_uibp_why_choose() -> Dict[str, Any]:
    """
    取得「為什麼選擇校學士」的說明

    回傳選擇校學士學位的理由與好處。
    適合回答「為什麼要讀校學士」、「校學士的好處」等問題。

    Returns:
        Dictionary with reasons to choose UIBP

    Examples:
        nchu_uibp_why_choose()
    """
    topic_key = "Why?為什麼選擇校學士學位？"
    return {
        "topic": topic_key,
        "content": _content.get(topic_key, "")
    }


@mcp.tool()
def nchu_uibp_who_can_apply() -> Dict[str, Any]:
    """
    取得「誰可以申請校學士」的說明

    回傳校學士申請資格與畢業門檻等要求。
    適合回答「誰可以申請校學士」、「校學士申請資格」、「校學士畢業學分」等問題。

    Returns:
        Dictionary with eligibility requirements

    Examples:
        nchu_uibp_who_can_apply()
    """
    topic_key = "Who?誰可以申請？"
    return {
        "topic": topic_key,
        "content": _content.get(topic_key, "")
    }


@mcp.tool()
def nchu_uibp_future_development() -> Dict[str, Any]:
    """
    取得「校學士未來發展」的說明

    回傳校學士學位的未來發展與展望。
    適合回答「校學士未來出路」、「校學士發展」等問題。

    Returns:
        Dictionary with future development information

    Examples:
        nchu_uibp_future_development()
    """
    topic_key = "Future?校學士學位的未來發展？"
    return {
        "topic": topic_key,
        "content": _content.get(topic_key, "")
    }


@mcp.tool()
def nchu_uibp_important_notes() -> Dict[str, Any]:
    """
    取得校學士重要提醒事項

    回傳修讀校學士的重要注意事項。
    適合回答「校學士注意事項」、「校學士限制」等問題。

    Returns:
        Dictionary with important notes

    Examples:
        nchu_uibp_important_notes()
    """
    results = {}

    # 取得重要提醒與修讀期間變動
    for key in ["重要提醒！", "修讀期間的變動"]:
        if key in _content:
            results[key] = _content[key]

    return {
        "notes": results,
        "total_items": len(results)
    }


@mcp.tool()
def nchu_uibp_introduction_stats() -> Dict[str, Any]:
    """
    顯示校學士簡介資料統計資訊

    Returns:
        Dictionary with statistics about introduction data
    """
    return {
        "total_topics": len(_content),
        "topics": list(_content.keys()),
        "dataset_name": _metadata.get("dataset_name", ""),
        "institution": _metadata.get("institution", ""),
        "department": _metadata.get("department", ""),
        "scraped_date": _metadata.get("scraped_date", ""),
        "sources_count": len(_metadata.get("sources", [])),
        "images_count": len(_images)
    }


@mcp.tool()
def nchu_uibp_get_sources() -> Dict[str, Any]:
    """
    取得校學士簡介資料來源

    回傳資料的來源網址與說明。

    Returns:
        Dictionary with data sources

    Examples:
        nchu_uibp_get_sources()
    """
    return {
        "sources": _metadata.get("sources", []),
        "images": _images
    }


@mcp.tool()
def nchu_uibp_get_image(image_index: int = 0) -> Dict[str, Any]:
    """
    取得校學士簡介圖片

    回傳校學士簡介的圖片資訊，包含 cover_url 欄位供前端顯示。

    Args:
        image_index: 圖片索引（從0開始），預設為0（第一張圖片）

    Returns:
        Dictionary with image info including cover_url

    Examples:
        nchu_uibp_get_image()      # 取得第一張圖片
        nchu_uibp_get_image(0)     # 取得第一張圖片（校學士懶人包）
    """
    if not _images:
        return {"error": "沒有可用的圖片"}

    if image_index < 0 or image_index >= len(_images):
        return {
            "error": f"圖片索引超出範圍，可用範圍：0 到 {len(_images) - 1}",
            "available_images": [
                {"index": i, "description": img.get("description", "")}
                for i, img in enumerate(_images)
            ]
        }

    image_info = _images[image_index]
    image_url = image_info.get("url", "")

    if not image_url:
        return {"error": "圖片 URL 不存在"}

    return {
        "description": image_info.get("description", "校學士簡介圖片"),
        "cover_url": image_url,
        "source_page": image_info.get("source_page", "")
    }


@mcp.tool()
def nchu_uibp_list_images() -> Dict[str, Any]:
    """
    列出所有可用的校學士簡介圖片

    Returns:
        Dictionary with available images list

    Examples:
        nchu_uibp_list_images()
    """
    images = _images
    return {
        "total_images": len(images),
        "images": [
            {
                "index": i,
                "description": img.get("description", ""),
                "source_page": img.get("source_page", ""),
                "url": img.get("url", "")
            }
            for i, img in enumerate(images)
        ],
        "usage_hint": "使用 nchu_uibp_get_image(index) 來直接顯示圖片"
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
