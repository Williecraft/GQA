#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FastMCP tool for searching and retrieving unified forms.
Provides student-oriented query tools for NCHU downloadable forms from OAA, Library, and UIBP.
註：本 API 專注於「表單下載」，提供教務處、圖書館、校學士等各單位表單查詢服務
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any

from mcp.server.fastmcp import FastMCP

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class UnifiedForms:
    """
    Provides functionality to search and query the unified forms data.
    """
    def __init__(self, data_file_path="data/forms/unified_forms.json"):
        self.parent_dir = Path(__file__).parent.parent
        self.data_file_path = self.parent_dir / data_file_path
        self.forms_data: List[Dict] = []
        self.metadata: Dict = {}
        self.load_data()

    def load_data(self) -> bool:
        """Loads the unified forms data from the JSON file."""
        try:
            if self.data_file_path.exists():
                with open(self.data_file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.forms_data = data.get("data", [])
                self.metadata = data.get("metadata", {})
                if self.forms_data:
                    logger.info(f"✓ Loaded {len(self.forms_data)} unified forms.")
                    return True
            logger.warning(f"⚠ Unified forms data file not found or empty: {self.data_file_path}")
            return False
        except Exception as e:
            logger.error(f"✗ Failed to load unified forms data: {e}", exc_info=True)
            return False

    def search_forms(
        self,
        keyword: str = "",
        source: str = "",
        contact: str = "",
        limit: int = 5
    ) -> Dict[str, Any]:
        """
        Search unified forms by keyword, source, and contact.

        Args:
            keyword: Search keyword for title and description
            source: Filter by source (oaa, library, uibp)
            contact: Filter by contact department/unit
            limit: Maximum number of results

        Returns:
            Dictionary containing search results and metadata
        """
        if not self.forms_data:
            return {"results": [], "total": 0, "message": "沒有表單資料可供查詢"}

        matching_forms = []
        for form in self.forms_data:
            # Keyword search in title and description
            if keyword:
                title = form.get("title", "")
                description = form.get("description", "") or ""
                if keyword.strip().lower() not in (title + description).lower():
                    continue

            # Source filtering
            if source:
                form_source = form.get("source", "")
                if source.strip().lower() != form_source.lower():
                    continue

            # Contact filtering
            if contact:
                form_contact = form.get("contact") or ""
                if contact.strip().lower() not in form_contact.lower():
                    continue

            matching_forms.append(form)

        # Sort results by title
        matching_forms.sort(key=lambda x: x.get('title', ''))

        return {
            "metadata": self.metadata,
            "results": matching_forms[:limit],
            "total": len(matching_forms),
            "showing": len(matching_forms[:limit]),
        }



# Initialize the tool
unified_forms_service = UnifiedForms()
mcp = FastMCP("nchu_unified_forms")

@mcp.tool()
def unified_forms_search(
    keyword: str = "",
    source: str = "",
    contact: str = "",
    limit: int = 5
) -> str:
    """
    搜尋中興大學各單位表單（教務處、圖書館、校學士）

    Args:
        keyword: 搜尋關鍵字（在標題和說明中搜尋）
        source: 來源篩選（可選：oaa=教務處, library=圖書館, uibp=校學士）
        contact: 承辦單位篩選（例如："註冊組"、"館長室"）
        limit: 最多回傳幾筆結果（預設5筆）

    Returns:
        JSON格式的表單清單，每個表單包含：
        - id: 表單唯一識別碼
        - source: 來源（oaa=教務處, library=圖書館, uibp=校學士）
        - title: 表單標題
        - description: 表單說明
        - file_links: 檔案下載連結列表（包含url和type，如PDF、DOCX、ODT等）
        - contact: 承辦單位聯絡資訊
        - updated_at: 資料更新時間
    """
    try:
        results = unified_forms_service.search_forms(
            keyword=keyword,
            source=source,
            contact=contact,
            limit=limit
        )
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Error in unified_forms_search: {e}", exc_info=True)
        return json.dumps({"error": str(e), "results": [], "total": 0}, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    mcp.run(transport="stdio")
