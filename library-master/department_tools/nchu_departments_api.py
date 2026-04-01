#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FastMCP tool that provides NCHU department/college lookup and search functionality."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP


class NCHUDepartmentSearcher:
    """中興大學系所搜尋器"""

    def __init__(self, data_path: str = "data/departments/nchu_departments.json"):
        self.parent_dir = Path(__file__).parent.parent
        self.data_path = self.parent_dir / data_path
        self.data: dict[str, Any] = {}
        self._load_data()

    def _load_data(self):
        if not self.data_path.exists():
            raise RuntimeError(f"資料檔案不存在: {self.data_path}")
        with open(self.data_path, "r", encoding="utf-8") as f:
            self.data = json.load(f)

    def get_all_colleges(self) -> dict[str, Any]:
        """取得所有學院列表"""
        colleges = []
        for college in self.data.get("colleges", []):
            dept_count = len(college.get("departments", []))
            colleges.append({
                "college": college["college"],
                "college_en": college["college_en"],
                "website": college.get("website", ""),
                "department_count": dept_count,
            })
        return {
            "university": self.data.get("university", ""),
            "university_en": self.data.get("university_en", ""),
            "total_colleges": len(colleges),
            "colleges": colleges,
        }

    def get_college_departments(self, college_keyword: str) -> dict[str, Any]:
        """取得特定學院的所有系所"""
        keyword = college_keyword.lower()
        for college in self.data.get("colleges", []):
            if (keyword in college["college"].lower()
                    or keyword in college["college_en"].lower()
                    or keyword in college.get("college_abbreviation", "").lower()):
                return {
                    "found": True,
                    "college": college["college"],
                    "college_en": college["college_en"],
                    "college_website": college.get("website", ""),
                    "total_departments": len(college["departments"]),
                    "departments": college["departments"],
                }
        return {
            "found": False,
            "message": f"找不到包含「{college_keyword}」的學院",
            "available_colleges": [c["college"] for c in self.data.get("colleges", [])],
        }

    def search_departments(self, keyword: str) -> dict[str, Any]:
        """搜尋系所（支援中文名、英文名、簡稱）"""
        keyword_lower = keyword.lower()
        results = []

        for college in self.data.get("colleges", []):
            for dept in college.get("departments", []):
                score = 0
                matched_fields = []

                # 全名匹配（權重最高）
                if keyword_lower in dept["name"].lower():
                    score += 3
                    matched_fields.append("name")
                if keyword_lower in dept["name_en"].lower():
                    score += 3
                    matched_fields.append("name_en")

                # 簡稱匹配
                if keyword_lower in dept.get("abbreviation", "").lower():
                    score += 5
                    matched_fields.append("abbreviation")

                # 學院名匹配
                if (keyword_lower in college["college"].lower()
                        or keyword_lower in college.get("college_abbreviation", "").lower()):
                    score += 1
                    matched_fields.append("college")

                if score > 0:
                    results.append({
                        "college": college["college"],
                        "college_en": college["college_en"],
                        "college_website": college.get("website", ""),
                        "department": dept["name"],
                        "department_en": dept["name_en"],
                        "abbreviation": dept.get("abbreviation", ""),
                        "website": dept.get("website", ""),
                        "levels": dept.get("levels", []),
                        "relevance_score": score,
                        "matched_fields": matched_fields,
                    })

        results.sort(key=lambda x: x["relevance_score"], reverse=True)

        return {
            "keyword": keyword,
            "total": len(results),
            "results": results,
        }

    def get_all_departments(self) -> dict[str, Any]:
        """取得所有系所列表"""
        all_depts = []
        for college in self.data.get("colleges", []):
            for dept in college.get("departments", []):
                all_depts.append({
                    "college": college["college"],
                    "department": dept["name"],
                    "abbreviation": dept.get("abbreviation", ""),
                    "website": dept.get("website", ""),
                    "levels": dept.get("levels", []),
                })

        return {
            "university": self.data.get("university", ""),
            "total_departments": len(all_depts),
            "departments": all_depts,
        }

    def search_by_level(self, level: str) -> dict[str, Any]:
        """依學制搜尋系所（如：學士班、碩士班、博士班）"""
        results = []
        for college in self.data.get("colleges", []):
            for dept in college.get("departments", []):
                if level in dept.get("levels", []):
                    results.append({
                        "college": college["college"],
                        "department": dept["name"],
                        "abbreviation": dept.get("abbreviation", ""),
                        "website": dept.get("website", ""),
                        "levels": dept.get("levels", []),
                    })

        return {
            "level": level,
            "total": len(results),
            "results": results,
        }

    def get_department_website(self, keyword: str) -> dict[str, Any]:
        """查詢系所官方網站"""
        keyword_lower = keyword.lower()
        results = []

        for college in self.data.get("colleges", []):
            # 檢查學院本身是否匹配
            college_match = (
                keyword_lower in college["college"].lower()
                or keyword_lower in college["college_en"].lower()
                or keyword_lower in college.get("college_abbreviation", "").lower()
            )
            if college_match and college.get("website"):
                results.append({
                    "type": "college",
                    "name": college["college"],
                    "name_en": college["college_en"],
                    "website": college["website"],
                })

            for dept in college.get("departments", []):
                dept_match = (
                    keyword_lower in dept["name"].lower()
                    or keyword_lower in dept["name_en"].lower()
                    or keyword_lower in dept.get("abbreviation", "").lower()
                )
                if dept_match:
                    website = dept.get("website", "")
                    results.append({
                        "type": "department",
                        "name": dept["name"],
                        "name_en": dept["name_en"],
                        "college": college["college"],
                        "website": website if website else f"（無獨立網站，請參考學院官網：{college.get('website', '未提供')}）",
                    })

        return {
            "keyword": keyword,
            "total": len(results),
            "results": results,
        }


# 初始化全域搜尋器
searcher = NCHUDepartmentSearcher()

mcp = FastMCP("nchu_departments")


@mcp.tool()
def nchu_get_all_colleges() -> str:
    """Get a list of all colleges at National Chung Hsing University (NCHU).

    Returns:
        JSON string containing all colleges with their English names, websites, and department counts
    """
    try:
        results = searcher.get_all_colleges()
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得學院列表時發生錯誤: {str(e)}",
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_get_college_departments(college_keyword: str) -> str:
    """Get all departments under a specific college at NCHU.

    Args:
        college_keyword: College name keyword to search for (e.g., "文學", "工學", "電資", "管理", "Engineering", "Science")

    Returns:
        JSON string containing all departments in the matched college with their levels (學士班/碩士班/博士班) and websites
    """
    try:
        results = searcher.get_college_departments(college_keyword)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得學院系所時發生錯誤: {str(e)}",
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_search_departments(keyword: str) -> str:
    """Search for departments at NCHU by keyword.

    Supports searching by Chinese name, English name, or abbreviation.
    Examples: "資工", "computer science", "電機系", "化學", "law", "獸醫"

    Args:
        keyword: Search keyword (department name, abbreviation, or English name)

    Returns:
        JSON string containing matching departments with college info, academic levels, and websites
    """
    try:
        results = searcher.search_departments(keyword)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋系所時發生錯誤: {str(e)}",
            "results": [],
            "total": 0,
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_get_all_departments() -> str:
    """Get a complete list of all departments at NCHU, organized by college.

    Returns:
        JSON string containing all departments with their college, abbreviation, websites, and academic levels
    """
    try:
        results = searcher.get_all_departments()
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得系所列表時發生錯誤: {str(e)}",
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_search_departments_by_level(level: str) -> str:
    """Search NCHU departments by academic level.

    Args:
        level: Academic level to filter by. Options: 學士班, 碩士班, 博士班, 碩士在職專班, 進修學士班

    Returns:
        JSON string containing departments that offer the specified academic level, with their websites
    """
    try:
        results = searcher.search_by_level(level)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"依學制搜尋系所時發生錯誤: {str(e)}",
            "results": [],
            "total": 0,
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_get_department_website(keyword: str) -> str:
    """Look up the official website of an NCHU college or department.

    Searches by Chinese name, English name, or abbreviation and returns the official website URL.
    Examples: "資工系", "電機", "管理學院", "law", "veterinary"

    Args:
        keyword: Search keyword (college/department name, abbreviation, or English name)

    Returns:
        JSON string containing matched colleges/departments and their official website URLs
    """
    try:
        results = searcher.get_department_website(keyword)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"查詢系所官網時發生錯誤: {str(e)}",
            "results": [],
            "total": 0,
        }, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
