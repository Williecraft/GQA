#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校學士申請說明查詢工具"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP


def _load_data():
    """Load data from JSON file."""
    parent_dir = Path(__file__).parent.parent
    json_path = parent_dir / "data/university_bachelor/university_bachelor_data.json"
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)


DATA = _load_data()
mcp = FastMCP("nchu_university_bachelor")


@mcp.tool()
def university_bachelor_search(keyword: str, limit: int = 5) -> Dict:
    """搜尋相關內容

    Args:
        keyword: 搜尋關鍵字
        limit: 最多回傳幾筆結果 (default: 5)

    Returns:
        JSON格式的搜尋結果
    """
    try:
        # 在DATA的sections中搜尋包含keyword的段落
        results = []
        sections = DATA.get("sections", [])
        
        for section in sections:
            heading = section.get("heading", "")
            content = section.get("content", "")
            
            if keyword.lower() in heading.lower() or keyword.lower() in content.lower():
                results.append({
                    "heading": heading,
                    "content": content
                })

        return {
            "keyword": keyword,
            "results": results[:limit],
            "total": len(results),
            "showing": min(limit, len(results))
        }

    except Exception as e:
        return {"error": str(e), "results": [], "total": 0}


@mcp.tool()
def university_bachelor_get_section(section_name: str) -> Dict:
    """取得特定段落的完整內容

    Args:
        section_name: 段落名稱

    Returns:
        JSON格式的段落內容
    """
    try:
        # 根據heading名稱找到對應的section並回傳
        sections = DATA.get("sections", [])
        
        for section in sections:
            heading = section.get("heading", "")
            if section_name.lower() in heading.lower() or heading.lower() in section_name.lower():
                return {
                    "heading": heading,
                    "content": section.get("content", ""),
                    "found": True
                }
        
        # 找不到時，列出所有可用段落
        available_sections = [s.get("heading", "") for s in sections]
        return {
            "found": False,
            "message": f"找不到段落：{section_name}",
            "available_sections": available_sections
        }

    except Exception as e:
        return {"error": str(e), "found": False}


@mcp.tool()
def university_bachelor_list_sections(format: str) -> Dict:
    """列出所有段落標題

    Args:
        format: 輸出格式，請輸入 "json"

    Returns:
        JSON格式的段落標題列表
    """
    try:
        # 回傳所有sections的heading
        sections = DATA.get("sections", [])
        headings = [section.get("heading", "") for section in sections]

        return {
            "title": DATA.get("title", ""),
            "sections": headings,
            "total": len(headings)
        }

    except Exception as e:
        return {"error": str(e), "sections": [], "total": 0}


@mcp.tool()
def university_bachelor_get_summary(format: str) -> Dict:
    """取得摘要說明

    Args:
        format: 輸出格式，請輸入 "json"

    Returns:
        文件的標題和摘要
    """
    try:
        # 回傳DATA的title和summary
        return {
            "title": DATA.get("title", ""),
            "summary": DATA.get("summary", ""),
            "total_sections": len(DATA.get("sections", []))
        }

    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    mcp.run(transport="stdio")

