#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中興大學機構典藏（NCHU IR）作者資料查詢 MCP Tool API

提供機構典藏作者資料查詢功能，支援：
- 按作者姓名搜尋
- 按研究主題（subjects）搜尋
- 綜合搜尋

此資料來源提供作者的出版數量和研究主題關鍵字。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Any

from mcp.server.fastmcp import FastMCP

# 初始化 FastMCP 伺服器
mcp = FastMCP("nchu_ir_search")

# 資料檔案路徑
DATA_FILE = Path(__file__).parent.parent / "data" / "teachers" / "nchu_ir_data.json"


class NCHUIRSearcher:
    """機構典藏搜尋器"""

    def __init__(self, data_file: Path = DATA_FILE):
        """初始化搜尋器

        Args:
            data_file: 資料檔案路徑
        """
        self.data_file = data_file
        self.authors: Dict[str, Dict[str, Any]] = {}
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

        self.authors = data.get("authors", {})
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
        """按作者姓名搜尋

        Args:
            name: 作者姓名
            exact_match: 是否精確匹配
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        results = []
        name_lower = name.lower()

        for author_name, author_data in self.authors.items():
            if exact_match:
                if author_name == name:
                    results.append(self._format_author(author_name, author_data))
            else:
                if name in author_name or name_lower in author_name.lower():
                    results.append(self._format_author(author_name, author_data))

            if len(results) >= limit:
                break

        # 按出版數量排序
        results.sort(key=lambda x: x["publication_count"], reverse=True)

        return {
            "results": results[:limit],
            "total": len(results),
            "query": {
                "name": name,
                "exact_match": exact_match,
            },
            "metadata": self._get_query_metadata(),
        }

    def search_by_subject(
        self,
        keywords: str,
        limit: int = 30
    ) -> Dict[str, Any]:
        """按研究主題搜尋

        在作者的研究主題（subjects）中搜尋

        Args:
            keywords: 搜尋關鍵字（空格分隔多個）
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        keyword_list = keywords.lower().split()
        scored_results = []

        for author_name, author_data in self.authors.items():
            subjects = author_data.get("subjects", [])
            if not subjects:
                continue

            # 計算匹配分數
            score = 0
            matched_subjects = []

            subjects_text = " ".join(subjects).lower()

            for keyword in keyword_list:
                if keyword in subjects_text:
                    score += 1
                    # 找出匹配的主題
                    for subject in subjects:
                        if keyword in subject.lower():
                            matched_subjects.append(subject)

            if score > 0:
                scored_results.append({
                    "author_name": author_name,
                    "author_data": author_data,
                    "score": score,
                    "matched_subjects": list(set(matched_subjects)),
                })

        # 按分數排序，同分則按出版數量排序
        scored_results.sort(
            key=lambda x: (x["score"], x["author_data"].get("publication_count", 0)),
            reverse=True
        )

        # 格式化結果
        results = []
        for item in scored_results[:limit]:
            result = self._format_author(item["author_name"], item["author_data"])
            result["matched_subjects"] = item["matched_subjects"]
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

    def search(
        self,
        keywords: str,
        min_publications: int = 0,
        limit: int = 30
    ) -> Dict[str, Any]:
        """綜合搜尋

        在作者姓名和研究主題中搜尋

        Args:
            keywords: 搜尋關鍵字
            min_publications: 最低出版數量篩選
            limit: 結果數量限制

        Returns:
            Dict: 搜尋結果
        """
        self._ensure_loaded()

        keyword_list = keywords.lower().split()
        scored_results = []

        for author_name, author_data in self.authors.items():
            # 出版數量篩選
            pub_count = author_data.get("publication_count", 0)
            if pub_count < min_publications:
                continue

            # 計算匹配分數
            score = 0
            matched_fields = []

            # 搜尋姓名
            name_lower = author_name.lower()
            for keyword in keyword_list:
                if keyword in name_lower:
                    score += 3
                    matched_fields.append("name")
                    break

            # 搜尋研究主題
            subjects = author_data.get("subjects", [])
            subjects_text = " ".join(subjects).lower()
            for keyword in keyword_list:
                if keyword in subjects_text:
                    score += 1
                    matched_fields.append("subjects")
                    break

            if score > 0:
                scored_results.append({
                    "author_name": author_name,
                    "author_data": author_data,
                    "score": score,
                    "matched_fields": list(set(matched_fields)),
                })

        # 按分數排序
        scored_results.sort(
            key=lambda x: (x["score"], x["author_data"].get("publication_count", 0)),
            reverse=True
        )

        # 格式化結果
        results = []
        for item in scored_results[:limit]:
            result = self._format_author(item["author_name"], item["author_data"])
            result["matched_fields"] = item["matched_fields"]
            result["relevance_score"] = item["score"]
            results.append(result)

        return {
            "results": results,
            "total": len(scored_results),
            "showing": len(results),
            "query": {
                "keywords": keywords,
                "min_publications": min_publications,
            },
            "metadata": self._get_query_metadata(),
        }

    def get_author_detail(self, name: str) -> Dict[str, Any]:
        """取得作者詳細資訊

        Args:
            name: 作者姓名

        Returns:
            Dict: 作者詳細資訊
        """
        self._ensure_loaded()

        author_data = self.authors.get(name)

        if author_data:
            return {
                "found": True,
                "author": self._format_author_detail(name, author_data),
                "metadata": self._get_query_metadata(),
            }
        else:
            return {
                "found": False,
                "message": f"找不到作者: {name}",
                "metadata": self._get_query_metadata(),
            }

    def get_top_authors(
        self,
        limit: int = 50
    ) -> Dict[str, Any]:
        """取得出版數量最多的作者

        Args:
            limit: 結果數量限制

        Returns:
            Dict: 作者列表
        """
        self._ensure_loaded()

        # 按出版數量排序
        sorted_authors = sorted(
            self.authors.items(),
            key=lambda x: x[1].get("publication_count", 0),
            reverse=True
        )

        results = [
            self._format_author(name, data)
            for name, data in sorted_authors[:limit]
        ]

        return {
            "results": results,
            "total": len(self.authors),
            "showing": len(results),
            "metadata": self._get_query_metadata(),
        }

    def list_popular_subjects(self, limit: int = 100) -> Dict[str, Any]:
        """列出熱門研究主題

        Args:
            limit: 結果數量限制

        Returns:
            Dict: 研究主題列表
        """
        self._ensure_loaded()

        subject_counts: Dict[str, int] = {}

        for author_data in self.authors.values():
            for subject in author_data.get("subjects", []):
                subject_counts[subject] = subject_counts.get(subject, 0) + 1

        subject_list = [
            {"subject": subject, "author_count": count}
            for subject, count in subject_counts.items()
        ]
        subject_list.sort(key=lambda x: x["author_count"], reverse=True)

        return {
            "subjects": subject_list[:limit],
            "total": len(subject_list),
            "showing": min(limit, len(subject_list)),
            "metadata": self._get_query_metadata(),
        }

    def _format_author(self, name: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """格式化作者資料（簡略版）

        Args:
            name: 作者姓名
            data: 作者原始資料

        Returns:
            Dict: 格式化後的作者資料
        """
        subjects = data.get("subjects", [])
        return {
            "name": name,
            "publication_count": data.get("publication_count", 0),
            "subjects": subjects[:20],  # 只顯示前 20 個主題
            "subjects_count": len(subjects),
        }

    def _format_author_detail(self, name: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """格式化作者資料（完整版）

        Args:
            name: 作者姓名
            data: 作者原始資料

        Returns:
            Dict: 格式化後的作者資料
        """
        subjects = data.get("subjects", [])
        return {
            "name": name,
            "publication_count": data.get("publication_count", 0),
            "subjects": subjects,
            "subjects_count": len(subjects),
        }

    def _get_query_metadata(self) -> Dict[str, Any]:
        """取得查詢元資訊

        Returns:
            Dict: 查詢元資訊
        """
        return {
            "source": self.metadata.get("source", ""),
            "source_url": self.metadata.get("source_url", ""),
            "data_updated": self.metadata.get("fetched_at", ""),
            "total_records": self.metadata.get("total_records", 0),
            "total_authors": self.metadata.get("total_authors", 0),
            "total_subjects": self.metadata.get("total_subjects", 0),
        }


# 初始化全域搜尋器
searcher = NCHUIRSearcher()


@mcp.tool()
def nchu_ir_search_by_name(
    name: str,
    exact_match: bool = False,
    limit: int = 30
) -> str:
    """Search NCHU Institutional Repository (IR) authors by name.

    NCHU IR contains academic publications including theses, dissertations,
    journal articles, and conference papers.

    Args:
        name: Author name to search for
        exact_match: Whether to use exact match (default: False)
        limit: Maximum number of results to return (default: 30)

    Returns:
        JSON string containing search results with publication counts and research subjects
    """
    try:
        results = searcher.search_by_name(name, exact_match, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋作者時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_ir_search_by_subject(
    keywords: str,
    limit: int = 30
) -> str:
    """Search NCHU IR authors by research subjects/topics.

    This searches in authors' research subjects (keywords from their publications).
    Multiple keywords can be provided separated by spaces.

    Args:
        keywords: Research subject keywords to search for (space-separated)
        limit: Maximum number of results to return (default: 30)

    Returns:
        JSON string containing search results sorted by relevance
    """
    try:
        results = searcher.search_by_subject(keywords, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋作者時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_ir_search(
    keywords: str,
    min_publications: int = 0,
    limit: int = 30
) -> str:
    """General search for NCHU IR authors.

    This tool searches across author names and research subjects.
    Results are sorted by relevance.

    Args:
        keywords: Search keywords (space-separated)
        min_publications: Minimum publication count filter (default: 0)
        limit: Maximum number of results to return (default: 30)

    Returns:
        JSON string containing search results sorted by relevance
    """
    try:
        results = searcher.search(keywords, min_publications, limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"搜尋作者時發生錯誤: {str(e)}",
            "results": [],
            "total": 0
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_ir_get_author_detail(name: str) -> str:
    """Get detailed information about a specific NCHU IR author.

    Args:
        name: Author name (exact match)

    Returns:
        JSON string containing detailed author information including all research subjects
    """
    try:
        results = searcher.get_author_detail(name)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得作者資訊時發生錯誤: {str(e)}",
            "found": False
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_ir_get_top_authors(limit: int = 50) -> str:
    """Get authors with the most publications in NCHU IR.

    Args:
        limit: Maximum number of results to return (default: 50)

    Returns:
        JSON string containing top authors sorted by publication count
    """
    try:
        results = searcher.get_top_authors(limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得作者列表時發生錯誤: {str(e)}",
            "results": []
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_ir_list_popular_subjects(limit: int = 100) -> str:
    """List popular research subjects in NCHU IR.

    Returns subjects sorted by the number of authors researching them.

    Args:
        limit: Maximum number of results to return (default: 100)

    Returns:
        JSON string containing popular research subjects
    """
    try:
        results = searcher.list_popular_subjects(limit)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得研究主題列表時發生錯誤: {str(e)}",
            "subjects": []
        }, ensure_ascii=False, indent=2)


@mcp.tool()
def nchu_ir_get_stats() -> str:
    """Get NCHU Institutional Repository database statistics.

    Returns:
        JSON string containing database statistics
    """
    try:
        metadata = searcher.get_metadata()
        return json.dumps({
            "statistics": {
                "source": metadata.get("source", ""),
                "source_url": metadata.get("source_url", ""),
                "oai_pmh_url": metadata.get("oai_pmh_url", ""),
                "total_records": metadata.get("total_records", 0),
                "total_authors": metadata.get("total_authors", 0),
                "total_subjects": metadata.get("total_subjects", 0),
                "data_updated": metadata.get("fetched_at", ""),
            }
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"取得統計資訊時發生錯誤: {str(e)}"
        }, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
