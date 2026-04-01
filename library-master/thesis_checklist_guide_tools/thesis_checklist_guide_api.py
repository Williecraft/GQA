#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""論文自我檢核表"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP


def _load_data():
    """Load data from JSON file."""
    parent_dir = Path(__file__).parent.parent
    json_path = parent_dir / "data/thesis_checklist_guide/thesis_checklist_guide_data.json"
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)


DATA = _load_data()
mcp = FastMCP("nchu_thesis_checklist_guide")


@mcp.tool()
def thesis_checklist_guide_search(keyword: str, limit: int = 5) -> Dict:
    """搜尋相關內容

    Args:
        keyword: 搜尋關鍵字
        limit: 最多回傳幾筆結果 (default: 5)

    Returns:
        JSON格式的搜尋結果
    """
    try:
        results = []
        keyword_lower = keyword.lower()

        # 搜尋 summary
        summary = DATA.get("summary", "")
        if keyword_lower in summary.lower():
            results.append({
                "type": "summary",
                "content": summary,
                "match": "summary"
            })

        # 搜尋 sections
        for section in DATA.get("sections", []):
            heading = section.get("heading", "")
            content = section.get("content", "")
            if keyword_lower in heading.lower() or keyword_lower in content.lower():
                results.append({
                    "type": "section",
                    "heading": heading,
                    "content": content,
                    "match": "heading" if keyword_lower in heading.lower() else "content"
                })

        # 限制回傳數量
        results = results[:limit]
        return {"results": results, "total": len(results)}

    except Exception as e:
        return {"error": str(e), "results": [], "total": 0}


@mcp.tool()
def thesis_checklist_guide_get_section(section_name: str) -> Dict:
    """取得特定段落的完整內容

    Args:
        section_name: 段落名稱

    Returns:
        JSON格式的段落內容
    """
    try:
        sections = DATA.get("sections", [])
        for section in sections:
            if section.get("heading", "").lower() == section_name.lower():
                return {"found": True, "section": section}
            # 也支援部分匹配
            if section_name.lower() in section.get("heading", "").lower():
                return {"found": True, "section": section}
        return {"found": False, "section": None, "message": f"找不到段落: {section_name}"}

    except Exception as e:
        return {"error": str(e), "results": [], "total": 0}


@mcp.tool()
def thesis_checklist_guide_list_sections(format: str) -> Dict:
    """列出所有段落標題

    Args:
        format: 輸出格式，請輸入 'json'

    Returns:
        JSON格式的段落標題列表
    """
    try:
        sections = DATA.get("sections", [])
        headings = [s.get("heading", "") for s in sections if s.get("heading")]
        return {"sections": headings, "total": len(headings)}

    except Exception as e:
        return {"error": str(e), "results": [], "total": 0}


@mcp.tool()
def thesis_checklist_guide_get_summary(format: str) -> Dict:
    """取得摘要說明

    Args:
        format: 輸出格式，請輸入 'json'

    Returns:
        文件的標題和摘要
    """
    try:
        return {
            "title": DATA.get("title", ""),
            "summary": DATA.get("summary", "")
        }

    except Exception as e:
        return {"error": str(e), "results": [], "total": 0}


if __name__ == "__main__":
    mcp.run(transport="stdio")
