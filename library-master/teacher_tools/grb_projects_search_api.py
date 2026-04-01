#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中興大學 GRB 政府研究資訊系統計畫查詢 MCP Tool API

提供 GRB 計畫資料查詢功能，支援：
- 按計畫主持人搜尋
- 按研究領域搜尋
- 按關鍵字搜尋
- 按年度搜尋
- 按組織/系所搜尋
- 綜合搜尋
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Any, Optional

from mcp.server.fastmcp import FastMCP

# 初始化 FastMCP 伺服器
mcp = FastMCP("nchu_grb_projects_search")

# 資料檔案路徑
DATA_FILE = Path(__file__).parent.parent / "data" / "teachers" / "grb_nchu_projects.json"


class GRBProjectSearcher:
    """GRB 計畫搜尋器"""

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
            researchers = project.get("researchers", "")

            if pi_name in project_pi or pi_name in researchers:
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
            field: 研究領域（如：畜牧獸醫、資訊科學等）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        results = []

        for project in self.projects:
            research_field = project.get("research_field", "")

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

        在計畫名稱、中英文關鍵字中搜尋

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
                project.get("project_name_en", ""),
                project.get("keywords_zh", ""),
                project.get("keywords_en", ""),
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
            year: 西元年度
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

    def search_by_organization(
        self,
        organization: str,
        limit: int = 50
    ) -> Dict[str, Any]:
        """按組織/系所搜尋

        Args:
            organization: 組織/系所名稱（支援部分匹配）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        results = []

        for project in self.projects:
            org = project.get("organization", "")

            if organization in org:
                results.append(self._format_project(project))

            if len(results) >= limit:
                break

        return {
            "results": results,
            "total": len(results),
            "query": {
                "organization": organization,
            },
            "metadata": self._get_query_metadata(),
        }

    def search_by_funding_agency(
        self,
        agency: str,
        limit: int = 50
    ) -> Dict[str, Any]:
        """按補助機構搜尋

        Args:
            agency: 補助機構名稱（如：科技部、國科會等）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        results = []

        for project in self.projects:
            funding_agency = project.get("funding_agency", "")

            if agency in funding_agency:
                results.append(self._format_project(project))

            if len(results) >= limit:
                break

        return {
            "results": results,
            "total": len(results),
            "query": {
                "agency": agency,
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
            year: 年度篩選（可選）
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
                if field not in project.get("research_field", ""):
                    continue

            if year:
                if project.get("year", 0) != year:
                    continue

            # 計算匹配分數
            score = 0
            matched_fields = []

            # 搜尋計畫名稱
            project_name = project.get("project_name", "").lower()
            project_name_en = project.get("project_name_en", "").lower()
            for keyword in keyword_list:
                if keyword in project_name or keyword in project_name_en:
                    score += 3
                    matched_fields.append("project_name")
                    break

            # 搜尋關鍵字
            keywords_text = (project.get("keywords_zh", "") + " " + project.get("keywords_en", "")).lower()
            for keyword in keyword_list:
                if keyword in keywords_text:
                    score += 2
                    matched_fields.append("keywords")
                    break

            # 搜尋主持人
            pi = project.get("pi_name", "").lower()
            for keyword in keyword_list:
                if keyword in pi:
                    score += 2
                    matched_fields.append("pi_name")
                    break

            # 搜尋組織
            org = project.get("organization", "").lower()
            for keyword in keyword_list:
                if keyword in org:
                    score += 1
                    matched_fields.append("organization")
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
            field = project.get("research_field", "")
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

    def list_funding_agencies(self) -> Dict[str, Any]:
        """列出所有補助機構

        Returns:
            Dict: 補助機構列表
        """
        self._ensure_loaded()

        agency_counts: Dict[str, int] = {}

        for project in self.projects:
            agency = project.get("funding_agency", "")
            if agency:
                agency_counts[agency] = agency_counts.get(agency, 0) + 1

        agency_list = [
            {"name": agency, "project_count": count}
            for agency, count in agency_counts.items()
        ]
        agency_list.sort(key=lambda x: x["project_count"], reverse=True)

        return {
            "funding_agencies": agency_list,
            "total": len(agency_list),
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
            "plan_no": project.get("plan_no", ""),
            "project_name": project.get("project_name", ""),
            "project_name_en": project.get("project_name_en", ""),
            "year": project.get("year", 0),
            "pi_name": project.get("pi_name", ""),
            "organization": project.get("organization", ""),
            "research_field": project.get("research_field", ""),
            "funding_agency": project.get("funding_agency", ""),
            "budget_k": project.get("budget_k", ""),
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
            "plan_no": project.get("plan_no", ""),
            "project_name": project.get("project_name", ""),
            "project_name_en": project.get("project_name_en", ""),
            "year": project.get("year", 0),
            "year_roc": project.get("year_roc", 0),
            "pi_name": project.get("pi_name", ""),
            "researchers": project.get("researchers", ""),
            "organization": project.get("organization", ""),
            "research_field": project.get("research_field", ""),
            "research_type": project.get("research_type", ""),
            "research_attribute": project.get("research_attribute", ""),
            "keywords_zh": project.get("keywords_zh", ""),
            "keywords_en": project.get("keywords_en", ""),
            "funding_agency": project.get("funding_agency", ""),
            "budget_k": project.get("budget_k", ""),
            "start_ym": project.get("start_ym", ""),
            "end_ym": project.get("end_ym", ""),
            "abstract_zh": project.get("abstract_zh", ""),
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
searcher = GRBProjectSearcher()


@mcp.tool()
def nchu_grb_search_by_pi(
    pi_name: str,
    limit: int = 50
) -> str:
    """Search NCHU GRB government research projects by principal investigator (PI) name.

    GRB (Government Research Bulletin) contains research projects funded by
    government agencies like MOST/NSTC (科技部/國科會).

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
def nchu_grb_search_by_field(
    field: str,
    limit: int = 50
) -> str:
    """Search NCHU GRB projects by research field.

    Args:
        field: Research field to search for (e.g., "畜牧獸醫", "資訊科學", "自然生態保育")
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
def nchu_grb_search_by_keywords(
    keywords: str,
    limit: int = 30
) -> str:
    """Search NCHU GRB projects by keywords.

    This searches in project names and keywords (Chinese and English).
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
def nchu_grb_search_by_year(
    year: int,
    limit: int = 100
) -> str:
    """Search NCHU GRB projects by year.

    Args:
        year: Year (Western calendar, e.g., 2023)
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
def nchu_grb_search_by_organization(
    organization: str,
    limit: int = 50
) -> str:
    """Search NCHU GRB projects by organization/department.

    Args:
        organization: Organization or department name (supports partial match)
        limit: Maximum number of results to return (default: 50)

    Returns:
        JSON string containing search results
    """
    try:
        results = searcher.search_by_organization(organization, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋計畫時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_grb_search_by_funding_agency(
    agency: str,
    limit: int = 50
) -> str:
    """Search NCHU GRB projects by funding agency.

    Args:
        agency: Funding agency name (e.g., "科技部", "國科會", "農業部")
        limit: Maximum number of results to return (default: 50)

    Returns:
        JSON string containing search results
    """
    try:
        results = searcher.search_by_funding_agency(agency, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋計畫時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_grb_search(
    keywords: str,
    pi_name: str | None = None,
    field: str | None = None,
    year: int | None = None,
    limit: int = 30
) -> str:
    """General search for NCHU GRB government research projects.

    This tool searches across project names, keywords, PI names, and organizations.
    Results are sorted by relevance.

    Args:
        keywords: Search keywords (space-separated)
        pi_name: Optional PI name filter
        field: Optional research field filter
        year: Optional year filter (Western calendar)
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
def nchu_grb_get_project_detail(project_id: str) -> str:
    """Get detailed information about a specific GRB project.

    Args:
        project_id: Project ID (from search results)

    Returns:
        JSON string containing detailed project information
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
def nchu_grb_list_research_fields() -> str:
    """List all research fields with project counts.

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
def nchu_grb_list_funding_agencies() -> str:
    """List all funding agencies with project counts.

    Returns:
        JSON string containing funding agency list
    """
    try:
        results = searcher.list_funding_agencies()
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得補助機構列表時發生錯誤: {str(e)}",
            "funding_agencies": []
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_grb_list_years() -> str:
    """List all years with project counts.

    Returns:
        JSON string containing year list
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
def nchu_grb_get_stats() -> str:
    """Get GRB projects database statistics.

    Returns:
        JSON string containing database statistics
    """
    try:
        metadata = searcher.get_metadata()
        return json.dumps({
            "statistics": {
                "source": metadata.get("source", ""),
                "source_url": metadata.get("source_url", ""),
                "total_projects": metadata.get("total_projects", 0),
                "unique_pis": metadata.get("unique_pis", 0),
                "research_fields": metadata.get("research_fields", 0),
                "unique_keywords": metadata.get("unique_keywords", 0),
                "year_range": metadata.get("year_range", {}),
                "data_updated": metadata.get("fetched_at", ""),
            }
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得統計資訊時發生錯誤: {str(e)}"
        }, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
