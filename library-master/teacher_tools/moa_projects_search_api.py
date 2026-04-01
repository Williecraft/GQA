#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中興大學農業部研究計畫查詢 MCP Tool API

提供農業部科技計畫資料查詢功能，支援：
- 按計畫主持人搜尋
- 按研究領域搜尋
- 按關鍵字搜尋
- 按年度搜尋
- 綜合搜尋
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Any, Optional

from mcp.server.fastmcp import FastMCP

# 初始化 FastMCP 伺服器
mcp = FastMCP("nchu_moa_projects_search")

# 資料檔案路徑
DATA_FILE = Path(__file__).parent.parent / "data" / "teachers" / "moa_nchu_projects.json"


class MOAProjectSearcher:
    """農業部計畫搜尋器"""

    def __init__(self, data_file: Path = DATA_FILE):
        """初始化搜尋器

        Args:
            data_file: 資料檔案路徑
        """
        self.data_file = data_file
        self.projects: List[Dict[str, Any]] = []
        self.metadata: Dict[str, Any] = {}
        self._loaded = False

    def _ensure_loaded(self):
        """確保資料已載入"""
        if self._loaded:
            return

        if not self.data_file.exists():
            raise RuntimeError(f"資料檔案不存在: {self.data_file}")

        with open(self.data_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.projects = data.get("projects", [])
        self.metadata = data.get("metadata", {})
        self._loaded = True

    def reload(self):
        """重新載入資料"""
        self._loaded = False
        self._ensure_loaded()

    def get_metadata(self) -> Dict[str, Any]:
        """取得資料元資訊

        Returns:
            Dict: 資料元資訊
        """
        self._ensure_loaded()
        return self.metadata

    def search_by_pi(
        self,
        pi_name: str,
        limit: int = 50
    ) -> Dict[str, Any]:
        """按計畫主持人搜尋

        Args:
            pi_name: 計畫主持人姓名
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        results = []

        for project in self.projects:
            project_pi = project.get("pi_name", "")

            if pi_name in project_pi:
                results.append(self._format_project(project))

            if len(results) >= limit:
                break

        return {
            "results": results,
            "total": len(results),
            "query": {
                "pi_name": pi_name,
            },
            "metadata": self._get_query_metadata(),
        }

    def search_by_field(
        self,
        field: str,
        limit: int = 50
    ) -> Dict[str, Any]:
        """按研究領域搜尋

        Args:
            field: 研究領域（如：畜牧獸醫類、園藝類等）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        results = []

        for project in self.projects:
            research_field = project.get("field", "")

            if field in research_field:
                results.append(self._format_project(project))

            if len(results) >= limit:
                break

        return {
            "results": results,
            "total": len(results),
            "query": {
                "field": field,
            },
            "metadata": self._get_query_metadata(),
        }

    def search_by_keywords(
        self,
        keywords: str,
        limit: int = 30
    ) -> Dict[str, Any]:
        """按關鍵字搜尋

        在計畫名稱、效益說明中搜尋

        Args:
            keywords: 搜尋關鍵字（空格分隔多個）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        keyword_list = keywords.lower().split()
        scored_results = []

        for project in self.projects:
            # 建立搜尋文字
            search_text = " ".join([
                project.get("project_name", ""),
                project.get("benefit", ""),
            ]).lower()

            # 計算匹配分數
            score = 0
            matched_keywords = []

            for keyword in keyword_list:
                if keyword in search_text:
                    score += 1
                    matched_keywords.append(keyword)

            if score > 0:
                scored_results.append({
                    "project": project,
                    "score": score,
                    "matched_keywords": matched_keywords,
                })

        # 按分數排序
        scored_results.sort(key=lambda x: x["score"], reverse=True)

        # 格式化結果
        results = []
        for item in scored_results[:limit]:
            result = self._format_project(item["project"])
            result["matched_keywords"] = item["matched_keywords"]
            result["relevance_score"] = item["score"]
            results.append(result)

        return {
            "results": results,
            "total": len(scored_results),
            "showing": len(results),
            "query": {
                "keywords": keywords,
            },
            "metadata": self._get_query_metadata(),
        }

    def search_by_year(
        self,
        year: int,
        limit: int = 100
    ) -> Dict[str, Any]:
        """按年度搜尋

        Args:
            year: 民國年度（如：112）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        results = []

        for project in self.projects:
            project_year = project.get("year", 0)

            if project_year == year:
                results.append(self._format_project(project))

            if len(results) >= limit:
                break

        return {
            "results": results,
            "total": len(results),
            "query": {
                "year": year,
            },
            "metadata": self._get_query_metadata(),
        }

    def search_by_category(
        self,
        category: str,
        limit: int = 50
    ) -> Dict[str, Any]:
        """按計畫類別搜尋

        Args:
            category: 計畫類別（如：科技）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        results = []

        for project in self.projects:
            cat = project.get("category", "")

            if category in cat:
                results.append(self._format_project(project))

            if len(results) >= limit:
                break

        return {
            "results": results,
            "total": len(results),
            "query": {
                "category": category,
            },
            "metadata": self._get_query_metadata(),
        }

    def search(
        self,
        keywords: str,
        pi_name: Optional[str] = None,
        field: Optional[str] = None,
        year: Optional[int] = None,
        limit: int = 30
    ) -> Dict[str, Any]:
        """綜合搜尋

        Args:
            keywords: 搜尋關鍵字
            pi_name: 計畫主持人篩選（可選）
            field: 研究領域篩選（可選）
            year: 年度篩選（可選，民國年）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        keyword_list = keywords.lower().split()
        scored_results = []

        for project in self.projects:
            # 篩選條件
            if pi_name:
                if pi_name not in project.get("pi_name", ""):
                    continue

            if field:
                if field not in project.get("field", ""):
                    continue

            if year:
                if project.get("year", 0) != year:
                    continue

            # 計算匹配分數
            score = 0
            matched_fields = []

            # 搜尋計畫名稱
            project_name = project.get("project_name", "").lower()
            for keyword in keyword_list:
                if keyword in project_name:
                    score += 3
                    matched_fields.append("project_name")
                    break

            # 搜尋效益說明
            benefit = project.get("benefit", "").lower()
            for keyword in keyword_list:
                if keyword in benefit:
                    score += 2
                    matched_fields.append("benefit")
                    break

            # 搜尋主持人
            pi = project.get("pi_name", "").lower()
            for keyword in keyword_list:
                if keyword in pi:
                    score += 2
                    matched_fields.append("pi_name")
                    break

            # 搜尋領域
            field_text = project.get("field", "").lower()
            for keyword in keyword_list:
                if keyword in field_text:
                    score += 1
                    matched_fields.append("field")
                    break

            if score > 0:
                scored_results.append({
                    "project": project,
                    "score": score,
                    "matched_fields": list(set(matched_fields)),
                })

        # 按分數排序
        scored_results.sort(key=lambda x: x["score"], reverse=True)

        # 格式化結果
        results = []
        for item in scored_results[:limit]:
            result = self._format_project(item["project"])
            result["matched_fields"] = item["matched_fields"]
            result["relevance_score"] = item["score"]
            results.append(result)

        return {
            "results": results,
            "total": len(scored_results),
            "showing": len(results),
            "query": {
                "keywords": keywords,
                "pi_name": pi_name,
                "field": field,
                "year": year,
            },
            "metadata": self._get_query_metadata(),
        }

    def get_project_detail(self, project_id: str) -> Dict[str, Any]:
        """取得計畫詳細資訊

        Args:
            project_id: 計畫編號

        Returns:
            Dict: 計畫詳細資訊
        """
        self._ensure_loaded()

        for project in self.projects:
            if project.get("project_id", "") == project_id:
                return {
                    "found": True,
                    "project": self._format_project_detail(project),
                    "metadata": self._get_query_metadata(),
                }

        return {
            "found": False,
            "message": f"找不到計畫: {project_id}",
            "metadata": self._get_query_metadata(),
        }

    def list_research_fields(self) -> Dict[str, Any]:
        """列出所有研究領域

        Returns:
            Dict: 研究領域列表
        """
        self._ensure_loaded()

        field_counts: Dict[str, int] = {}

        for project in self.projects:
            field = project.get("field", "")
            if field:
                field_counts[field] = field_counts.get(field, 0) + 1

        field_list = [
            {"name": field, "project_count": count}
            for field, count in field_counts.items()
        ]
        field_list.sort(key=lambda x: x["project_count"], reverse=True)

        return {
            "research_fields": field_list,
            "total": len(field_list),
            "metadata": self._get_query_metadata(),
        }

    def list_years(self) -> Dict[str, Any]:
        """列出所有年度

        Returns:
            Dict: 年度列表
        """
        self._ensure_loaded()

        year_counts: Dict[int, int] = {}

        for project in self.projects:
            year = project.get("year", 0)
            if year:
                year_counts[year] = year_counts.get(year, 0) + 1

        year_list = [
            {"year": year, "project_count": count}
            for year, count in year_counts.items()
        ]
        year_list.sort(key=lambda x: x["year"], reverse=True)

        return {
            "years": year_list,
            "total": len(year_list),
            "metadata": self._get_query_metadata(),
        }

    def _format_project(self, project: Dict[str, Any]) -> Dict[str, Any]:
        """格式化計畫資料（簡略版）

        Args:
            project: 計畫原始資料

        Returns:
            Dict: 格式化後的計畫資料
        """
        return {
            "project_id": project.get("project_id", ""),
            "project_name": project.get("project_name", ""),
            "year": project.get("year", 0),
            "pi_name": project.get("pi_name", ""),
            "organization": project.get("organization", ""),
            "field": project.get("field", ""),
            "category": project.get("category", ""),
            "total_budget": project.get("total_budget", 0),
        }

    def _format_project_detail(self, project: Dict[str, Any]) -> Dict[str, Any]:
        """格式化計畫資料（完整版）

        Args:
            project: 計畫原始資料

        Returns:
            Dict: 格式化後的計畫資料
        """
        return {
            "project_id": project.get("project_id", ""),
            "project_name": project.get("project_name", ""),
            "year": project.get("year", 0),
            "pi_name": project.get("pi_name", ""),
            "organization": project.get("organization", ""),
            "field": project.get("field", ""),
            "category": project.get("category", ""),
            "type": project.get("type", ""),
            "property": project.get("property", ""),
            "method": project.get("method", ""),
            "goal": project.get("goal", ""),
            "funding_dept": project.get("funding_dept", ""),
            "moa_budget": project.get("moa_budget", 0),
            "other_budget": project.get("other_budget", 0),
            "total_budget": project.get("total_budget", 0),
            "benefit": project.get("benefit", ""),
        }

    def _get_query_metadata(self) -> Dict[str, Any]:
        """取得查詢元資訊

        Returns:
            Dict: 查詢元資訊
        """
        return {
            "source": self.metadata.get("source", ""),
            "data_updated": self.metadata.get("fetched_at", ""),
            "total_projects": self.metadata.get("total_projects", 0),
            "unique_pis": self.metadata.get("unique_pis", 0),
        }


# 初始化全域搜尋器
searcher = MOAProjectSearcher()


@mcp.tool()
def nchu_moa_search_by_pi(
    pi_name: str,
    limit: int = 50
) -> str:
    """Search NCHU MOA (Ministry of Agriculture) research projects by principal investigator.

    These are agricultural science and technology projects funded by MOA.

    Args:
        pi_name: Principal investigator name to search for
        limit: Maximum number of results to return (default: 50)

    Returns:
        JSON string containing search results with project details
    """
    try:
        results = searcher.search_by_pi(pi_name, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋計畫時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_moa_search_by_field(
    field: str,
    limit: int = 50
) -> str:
    """Search NCHU MOA projects by research field.

    Args:
        field: Research field to search for (e.g., "畜牧獸醫類", "園藝類", "農業推廣類")
        limit: Maximum number of results to return (default: 50)

    Returns:
        JSON string containing search results
    """
    try:
        results = searcher.search_by_field(field, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋計畫時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_moa_search_by_keywords(
    keywords: str,
    limit: int = 30
) -> str:
    """Search NCHU MOA projects by keywords.

    This searches in project names and benefit descriptions.
    Multiple keywords can be provided separated by spaces.

    Args:
        keywords: Keywords to search for (space-separated)
        limit: Maximum number of results to return (default: 30)

    Returns:
        JSON string containing search results sorted by relevance
    """
    try:
        results = searcher.search_by_keywords(keywords, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋計畫時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_moa_search_by_year(
    year: int,
    limit: int = 100
) -> str:
    """Search NCHU MOA projects by year.

    Args:
        year: Year in ROC calendar (民國年, e.g., 112 for 2023)
        limit: Maximum number of results to return (default: 100)

    Returns:
        JSON string containing search results
    """
    try:
        results = searcher.search_by_year(year, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋計畫時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_moa_search(
    keywords: str,
    pi_name: str | None = None,
    field: str | None = None,
    year: int | None = None,
    limit: int = 30
) -> str:
    """General search for NCHU MOA agricultural research projects.

    This tool searches across project names, benefits, PI names, and fields.
    Results are sorted by relevance.

    Args:
        keywords: Search keywords (space-separated)
        pi_name: Optional PI name filter
        field: Optional research field filter
        year: Optional year filter (ROC calendar)
        limit: Maximum number of results to return (default: 30)

    Returns:
        JSON string containing search results sorted by relevance
    """
    try:
        results = searcher.search(keywords, pi_name, field, year, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋計畫時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_moa_get_project_detail(project_id: str) -> str:
    """Get detailed information about a specific MOA project.

    Args:
        project_id: Project ID (from search results)

    Returns:
        JSON string containing detailed project information including benefit description
    """
    try:
        results = searcher.get_project_detail(project_id)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得計畫資訊時發生錯誤: {str(e)}",
            "found": False
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_moa_list_research_fields() -> str:
    """List all MOA research fields with project counts.

    Returns:
        JSON string containing research field list
    """
    try:
        results = searcher.list_research_fields()
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得研究領域列表時發生錯誤: {str(e)}",
            "research_fields": []
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_moa_list_years() -> str:
    """List all years with MOA project counts.

    Returns:
        JSON string containing year list (ROC calendar years)
    """
    try:
        results = searcher.list_years()
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得年度列表時發生錯誤: {str(e)}",
            "years": []
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_moa_get_stats() -> str:
    """Get MOA projects database statistics.

    Returns:
        JSON string containing database statistics
    """
    try:
        metadata = searcher.get_metadata()
        return json.dumps({
            "statistics": {
                "source": metadata.get("source", ""),
                "source_url": metadata.get("source_url", ""),
                "api_url": metadata.get("api_url", ""),
                "total_projects": metadata.get("total_projects", 0),
                "unique_pis": metadata.get("unique_pis", 0),
                "fields": metadata.get("fields", 0),
                "data_updated": metadata.get("fetched_at", ""),
            }
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得統計資訊時發生錯誤: {str(e)}"
        }, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
