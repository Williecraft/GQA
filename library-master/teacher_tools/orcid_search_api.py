#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中興大學 ORCID 研究者資料查詢 MCP Tool API

提供 ORCID 研究者資料查詢功能，支援：
- 按姓名搜尋（中英文）
- 按部門搜尋
- 按關鍵字（研究領域）搜尋
- 按職位搜尋
- 綜合搜尋
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Any, Optional

from mcp.server.fastmcp import FastMCP

# 初始化 FastMCP 伺服器
mcp = FastMCP("nchu_orcid_search")

# 資料檔案路徑
DATA_FILE = Path(__file__).parent.parent / "data" / "teachers" / "orcid_data.json"


class ORCIDSearcher:
    """ORCID 研究者搜尋器"""

    def __init__(self, data_file: Path = DATA_FILE):
        """初始化搜尋器

        Args:
            data_file: 資料檔案路徑
        """
        self.data_file = data_file
        self.researchers: List[Dict[str, Any]] = []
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

        self.researchers = data.get("researchers", [])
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

    def search_by_name(
        self,
        name: str,
        exact_match: bool = False,
        limit: int = 30
    ) -> Dict[str, Any]:
        """按姓名搜尋

        Args:
            name: 研究者姓名（中文或英文）
            exact_match: 是否精確匹配
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        results = []
        name_lower = name.lower()

        for researcher in self.researchers:
            name_en = researcher.get("name_en", "").lower()
            chinese_name = researcher.get("chinese_name", "")
            other_names = researcher.get("other_names", [])

            if exact_match:
                if (name_en == name_lower or
                    chinese_name == name or
                    name in other_names):
                    results.append(self._format_researcher(researcher))
            else:
                if (name_lower in name_en or
                    name in chinese_name or
                    any(name in n for n in other_names)):
                    results.append(self._format_researcher(researcher))

            if len(results) >= limit:
                break

        return {
            "results": results,
            "total": len(results),
            "query": {
                "name": name,
                "exact_match": exact_match,
            },
            "metadata": self._get_query_metadata(),
        }

    def search_by_department(
        self,
        department: str,
        limit: int = 50
    ) -> Dict[str, Any]:
        """按部門搜尋

        Args:
            department: 部門名稱（支援部分匹配）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        results = []
        dept_lower = department.lower()

        for researcher in self.researchers:
            # 檢查中興大學職位
            nchu_positions = researcher.get("nchu_positions", [])
            matched = False

            for position in nchu_positions:
                dept = position.get("department", "").lower()
                if dept_lower in dept:
                    matched = True
                    break

            if matched:
                results.append(self._format_researcher(researcher))

            if len(results) >= limit:
                break

        return {
            "results": results,
            "total": len(results),
            "query": {
                "department": department,
            },
            "metadata": self._get_query_metadata(),
        }

    def search_by_keywords(
        self,
        keywords: str,
        limit: int = 30
    ) -> Dict[str, Any]:
        """按研究關鍵字搜尋

        Args:
            keywords: 研究關鍵字（空格分隔多個）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        keyword_list = keywords.lower().split()
        scored_results = []

        for researcher in self.researchers:
            researcher_keywords = researcher.get("keywords", [])
            if not researcher_keywords:
                continue

            # 計算匹配分數
            score = 0
            matched_keywords = []

            keywords_text = " ".join(researcher_keywords).lower()

            for keyword in keyword_list:
                if keyword in keywords_text:
                    score += 1
                    # 找出匹配的關鍵字
                    for k in researcher_keywords:
                        if keyword in k.lower():
                            matched_keywords.append(k)

            if score > 0:
                scored_results.append({
                    "researcher": researcher,
                    "score": score,
                    "matched_keywords": list(set(matched_keywords)),
                })

        # 按分數排序
        scored_results.sort(key=lambda x: x["score"], reverse=True)

        # 格式化結果
        results = []
        for item in scored_results[:limit]:
            result = self._format_researcher(item["researcher"])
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

    def search_by_role(
        self,
        role: str,
        limit: int = 50
    ) -> Dict[str, Any]:
        """按職位搜尋

        Args:
            role: 職位名稱（如：Professor, Associate Professor, PostDoc 等）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        results = []
        role_lower = role.lower()

        for researcher in self.researchers:
            nchu_positions = researcher.get("nchu_positions", [])
            matched = False

            for position in nchu_positions:
                pos_role = position.get("role", "").lower()
                if role_lower in pos_role:
                    matched = True
                    break

            if matched:
                results.append(self._format_researcher(researcher))

            if len(results) >= limit:
                break

        return {
            "results": results,
            "total": len(results),
            "query": {
                "role": role,
            },
            "metadata": self._get_query_metadata(),
        }

    def search(
        self,
        keywords: str,
        department: Optional[str] = None,
        role: Optional[str] = None,
        limit: int = 30
    ) -> Dict[str, Any]:
        """綜合搜尋

        在姓名、部門、研究關鍵字中搜尋

        Args:
            keywords: 搜尋關鍵字
            department: 部門篩選（可選）
            role: 職位篩選（可選）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        keyword_list = keywords.lower().split()
        scored_results = []

        for researcher in self.researchers:
            # 部門篩選
            if department:
                dept_match = False
                for position in researcher.get("nchu_positions", []):
                    if department.lower() in position.get("department", "").lower():
                        dept_match = True
                        break
                if not dept_match:
                    continue

            # 職位篩選
            if role:
                role_match = False
                for position in researcher.get("nchu_positions", []):
                    if role.lower() in position.get("role", "").lower():
                        role_match = True
                        break
                if not role_match:
                    continue

            # 計算匹配分數
            score = 0
            matched_fields = []

            # 搜尋姓名
            name_en = researcher.get("name_en", "").lower()
            chinese_name = researcher.get("chinese_name", "").lower()
            for keyword in keyword_list:
                if keyword in name_en or keyword in chinese_name:
                    score += 3
                    matched_fields.append("name")
                    break

            # 搜尋部門
            for position in researcher.get("nchu_positions", []):
                dept = position.get("department", "").lower()
                for keyword in keyword_list:
                    if keyword in dept:
                        score += 2
                        matched_fields.append("department")
                        break

            # 搜尋研究關鍵字
            keywords_text = " ".join(researcher.get("keywords", [])).lower()
            for keyword in keyword_list:
                if keyword in keywords_text:
                    score += 1
                    matched_fields.append("keywords")
                    break

            if score > 0:
                scored_results.append({
                    "researcher": researcher,
                    "score": score,
                    "matched_fields": list(set(matched_fields)),
                })

        # 按分數排序
        scored_results.sort(key=lambda x: x["score"], reverse=True)

        # 格式化結果
        results = []
        for item in scored_results[:limit]:
            result = self._format_researcher(item["researcher"])
            result["matched_fields"] = item["matched_fields"]
            result["relevance_score"] = item["score"]
            results.append(result)

        return {
            "results": results,
            "total": len(scored_results),
            "showing": len(results),
            "query": {
                "keywords": keywords,
                "department": department,
                "role": role,
            },
            "metadata": self._get_query_metadata(),
        }

    def get_researcher_detail(self, orcid_id: str) -> Dict[str, Any]:
        """取得研究者詳細資訊

        Args:
            orcid_id: ORCID ID

        Returns:
            Dict: 研究者詳細資訊
        """
        self._ensure_loaded()

        for researcher in self.researchers:
            if researcher.get("orcid_id", "") == orcid_id:
                return {
                    "found": True,
                    "researcher": self._format_researcher_detail(researcher),
                    "metadata": self._get_query_metadata(),
                }

        return {
            "found": False,
            "message": f"找不到研究者: {orcid_id}",
            "metadata": self._get_query_metadata(),
        }

    def list_departments(self) -> Dict[str, Any]:
        """列出所有部門

        Returns:
            Dict: 部門列表
        """
        self._ensure_loaded()

        dept_counts: Dict[str, int] = {}

        for researcher in self.researchers:
            for position in researcher.get("nchu_positions", []):
                dept = position.get("department", "").strip()
                if dept:
                    dept_counts[dept] = dept_counts.get(dept, 0) + 1

        dept_list = [
            {"name": dept, "researcher_count": count}
            for dept, count in dept_counts.items()
        ]
        dept_list.sort(key=lambda x: x["researcher_count"], reverse=True)

        return {
            "departments": dept_list,
            "total": len(dept_list),
            "metadata": self._get_query_metadata(),
        }

    def list_roles(self) -> Dict[str, Any]:
        """列出所有職位

        Returns:
            Dict: 職位列表
        """
        self._ensure_loaded()

        role_counts: Dict[str, int] = {}

        for researcher in self.researchers:
            for position in researcher.get("nchu_positions", []):
                role = position.get("role", "").strip()
                if role:
                    role_counts[role] = role_counts.get(role, 0) + 1

        role_list = [
            {"name": role, "researcher_count": count}
            for role, count in role_counts.items()
        ]
        role_list.sort(key=lambda x: x["researcher_count"], reverse=True)

        return {
            "roles": role_list,
            "total": len(role_list),
            "metadata": self._get_query_metadata(),
        }

    def _format_researcher(self, researcher: Dict[str, Any]) -> Dict[str, Any]:
        """格式化研究者資料（簡略版）

        Args:
            researcher: 研究者原始資料

        Returns:
            Dict: 格式化後的研究者資料
        """
        return {
            "orcid_id": researcher.get("orcid_id", ""),
            "orcid_url": researcher.get("orcid_url", ""),
            "name_en": researcher.get("name_en", ""),
            "chinese_name": researcher.get("chinese_name", ""),
            "keywords": researcher.get("keywords", []),
            "nchu_positions": researcher.get("nchu_positions", []),
        }

    def _format_researcher_detail(self, researcher: Dict[str, Any]) -> Dict[str, Any]:
        """格式化研究者資料（完整版）

        Args:
            researcher: 研究者原始資料

        Returns:
            Dict: 格式化後的研究者資料
        """
        return {
            "orcid_id": researcher.get("orcid_id", ""),
            "orcid_url": researcher.get("orcid_url", ""),
            "name_en": researcher.get("name_en", ""),
            "given_name": researcher.get("given_name", ""),
            "family_name": researcher.get("family_name", ""),
            "chinese_name": researcher.get("chinese_name", ""),
            "other_names": researcher.get("other_names", []),
            "keywords": researcher.get("keywords", []),
            "employments": researcher.get("employments", []),
            "nchu_positions": researcher.get("nchu_positions", []),
        }

    def _get_query_metadata(self) -> Dict[str, Any]:
        """取得查詢元資訊

        Returns:
            Dict: 查詢元資訊
        """
        return {
            "source": self.metadata.get("source", ""),
            "data_updated": self.metadata.get("fetched_at", ""),
            "total_researchers": self.metadata.get("total_fetched", 0),
            "with_chinese_name": self.metadata.get("with_chinese_name", 0),
            "with_keywords": self.metadata.get("with_keywords", 0),
        }


# 初始化全域搜尋器
searcher = ORCIDSearcher()


@mcp.tool()
def nchu_orcid_search_by_name(
    name: str,
    exact_match: bool = False,
    limit: int = 30
) -> str:
    """Search NCHU researchers in ORCID database by name.

    ORCID is an international researcher identifier system.
    This searches for NCHU-affiliated researchers.

    Args:
        name: Researcher name to search for (Chinese or English)
        exact_match: Whether to use exact match (default: False)
        limit: Maximum number of results to return (default: 30)

    Returns:
        JSON string containing search results
    """
    try:
        results = searcher.search_by_name(name, exact_match, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋研究者時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_orcid_search_by_department(
    department: str,
    limit: int = 50
) -> str:
    """Search NCHU researchers by department.

    Args:
        department: Department name (supports partial match, e.g., "Electrical", "Life Sciences")
        limit: Maximum number of results to return (default: 50)

    Returns:
        JSON string containing search results
    """
    try:
        results = searcher.search_by_department(department, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋研究者時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_orcid_search_by_keywords(
    keywords: str,
    limit: int = 30
) -> str:
    """Search NCHU researchers by research keywords/expertise.

    This tool searches in researchers' ORCID keywords.
    Multiple keywords can be provided separated by spaces.

    Args:
        keywords: Research keywords to search for (space-separated)
        limit: Maximum number of results to return (default: 30)

    Returns:
        JSON string containing search results sorted by relevance
    """
    try:
        results = searcher.search_by_keywords(keywords, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋研究者時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_orcid_search_by_role(
    role: str,
    limit: int = 50
) -> str:
    """Search NCHU researchers by academic role/position.

    Args:
        role: Role to search for (e.g., "Professor", "Associate Professor", "PostDoc", "PhD Student")
        limit: Maximum number of results to return (default: 50)

    Returns:
        JSON string containing search results
    """
    try:
        results = searcher.search_by_role(role, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋研究者時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_orcid_search(
    keywords: str,
    department: str | None = None,
    role: str | None = None,
    limit: int = 30
) -> str:
    """General search for NCHU researchers in ORCID database.

    This tool searches across names, departments, and research keywords.
    Results are sorted by relevance.

    Args:
        keywords: Search keywords (space-separated)
        department: Optional department filter
        role: Optional role filter
        limit: Maximum number of results to return (default: 30)

    Returns:
        JSON string containing search results sorted by relevance
    """
    try:
        results = searcher.search(keywords, department, role, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋研究者時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_orcid_get_researcher_detail(orcid_id: str) -> str:
    """Get detailed information about a specific researcher by ORCID ID.

    Args:
        orcid_id: ORCID ID (e.g., "0000-0002-1234-5678")

    Returns:
        JSON string containing detailed researcher information including all employments
    """
    try:
        results = searcher.get_researcher_detail(orcid_id)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得研究者資訊時發生錯誤: {str(e)}",
            "found": False
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_orcid_list_departments() -> str:
    """List all NCHU departments with researcher counts.

    Returns:
        JSON string containing department list
    """
    try:
        results = searcher.list_departments()
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得部門列表時發生錯誤: {str(e)}",
            "departments": []
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_orcid_list_roles() -> str:
    """List all academic roles/positions with researcher counts.

    Returns:
        JSON string containing role list
    """
    try:
        results = searcher.list_roles()
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得職位列表時發生錯誤: {str(e)}",
            "roles": []
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_orcid_get_stats() -> str:
    """Get ORCID database statistics.

    Returns:
        JSON string containing database statistics
    """
    try:
        metadata = searcher.get_metadata()
        return json.dumps({
            "statistics": {
                "source": metadata.get("source", ""),
                "query": metadata.get("query", ""),
                "total_found": metadata.get("total_found", 0),
                "total_fetched": metadata.get("total_fetched", 0),
                "with_chinese_name": metadata.get("with_chinese_name", 0),
                "with_keywords": metadata.get("with_keywords", 0),
                "data_updated": metadata.get("fetched_at", ""),
            }
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得統計資訊時發生錯誤: {str(e)}"
        }, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
