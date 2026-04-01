#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FastMCP tools for NCHU Library Forms search and information retrieval."""

import json
import os
from pathlib import Path
from typing import List, Dict, Optional
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

mcp = FastMCP("nchu_library_forms")

# Load environment variables
BASE_DIR = Path(__file__).resolve().parent
PARENT_DIR = BASE_DIR.parent
load_dotenv(PARENT_DIR / ".env")
EMBEDDING_API_URL = os.getenv("EMBEDDING_API_URL", "")

# Load forms data
DATA_DIR = Path(__file__).parent.parent / "data" / "forms"
FORMS_FILE = DATA_DIR / "library_forms.json"


def _load_forms_data() -> Dict:
    """Load library forms data from JSON file."""
    if not FORMS_FILE.exists():
        raise FileNotFoundError(f"Forms data file not found: {FORMS_FILE}")
    
    with open(FORMS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _search_forms(keyword: str, forms_data: List[Dict]) -> List[Dict]:
    """Search forms by keyword in title or description."""
    results = []
    keyword_lower = keyword.lower()
    
    for form in forms_data:
        title = form.get("title", "").lower()
        description = form.get("description", "").lower()
        contact = form.get("contact", "").lower()
        
        if (keyword_lower in title or 
            keyword_lower in description or 
            keyword_lower in contact):
            results.append(form)
    
    return results


@mcp.tool()
def library_forms_search(keyword: str) -> List[Dict]:
    """Search library forms by keyword - provides forms/documents information.
    
    🔍 PARTIAL INFORMATION: This tool only finds FORMS and DOCUMENTS.
    📋 For COMPLETE answers, also call 'library_staff_search' to find WHO handles this service.
    ⚡ RECOMMENDED: Use BOTH tools together when answering user questions about library services.
    
    Search through all library forms including application forms, regulations,
    and documents. Searches in title, description, and contact information.
    
    Args:
        keyword (str): Search keyword (supports Chinese characters).
                      Examples: "借書證", "校友", "眷屬", "申請", "規則"
    
    Returns:
        List[Dict]: List of matching forms, each containing:
            - 'title': Form title
            - 'file_links': List of downloadable files with:
                - 'url': Download URL
                - 'type': File type (PDF, DOCX, ODT, etc.)
                - 'description': File description
            - 'description': Optional form description
            - 'contact': Contact information (if available)
            - 'source_key': Source page key (101-108)
    
    💡 TIP: After calling this tool, always consider calling 'library_staff_search' 
    with the same query to provide complete information including staff contacts.
    """
    data = _load_forms_data()
    forms_data = data.get("data", [])
    
    results = _search_forms(keyword, forms_data)
    
    return results


@mcp.tool()
def library_forms_list_all() -> List[Dict]:
    """Get a complete list of all library forms.
    
    Returns all available library forms, applications, and documents.
    Useful for browsing or getting an overview of available forms.
    
    Returns:
        List[Dict]: List of all forms with complete information:
            - 'title': Form title
            - 'file_links': Downloadable files information
            - 'description': Form description (if available)
            - 'contact': Contact information (if available)
            - 'source_key': Source page key (101-108)
    """
    data = _load_forms_data()
    return data.get("data", [])


@mcp.tool()
def library_forms_get_by_title(title: str) -> Optional[Dict]:
    """Get a specific form by exact or partial title match.
    
    💡 COMPLEMENTARY INFO: This tool provides form details. Consider also using 
    'library_get_staff_by_name' or 'library_search_staff' to find who handles this form.
    
    Args:
        title (str): Form title (exact or partial match).
                    Examples: "申請眷屬閱覽證", "校友借書證", "圖書館閱覽規則"
    
    Returns:
        Dict: Form information if found, None if not found:
            - 'title': Form title
            - 'file_links': List of downloadable files
            - 'description': Form description (if available)
            - 'contact': Contact information (if available)
            - 'source_key': Source page key (101-108)
    """
    data = _load_forms_data()
    forms_data = data.get("data", [])
    
    # Try exact match first
    for form in forms_data:
        if form.get("title", "") == title:
            return form
    
    # Try partial match
    title_lower = title.lower()
    for form in forms_data:
        if title_lower in form.get("title", "").lower():
            return form
    
    return None


@mcp.tool()
def library_forms_get_by_key(source_key: int) -> List[Dict]:
    """Get all forms from a specific source page.
    
    The library forms are organized across multiple pages (key=101 to key=108).
    This tool retrieves all forms from a specific page.
    
    Args:
        source_key (int): Source page key (101-108).
                         101: Borrowing cards applications
                         102: Borrowing rules and regulations
                         103: Library services
                         104: Multimedia and equipment
                         105: Study rooms and spaces
                         106: Interlibrary loan
                         107: Teaching support
                         108: Other services
    
    Returns:
        List[Dict]: List of forms from the specified page.
    """
    if not (101 <= source_key <= 108):
        return []
    
    data = _load_forms_data()
    forms_data = data.get("data", [])
    
    results = [form for form in forms_data if form.get("source_key") == source_key]
    return results


@mcp.tool()
def library_forms_get_file_links(title: str) -> List[Dict]:
    """Get all file download links for a specific form.
    
    Retrieves all available file formats (PDF, DOCX, ODT, etc.) for a form.
    
    Args:
        title (str): Form title (exact or partial match).
    
    Returns:
        List[Dict]: List of file links, each containing:
            - 'url': Download URL
            - 'type': File type (PDF, DOCX, ODT, etc.)
            - 'description': File description
    """
    form = library_forms_get_by_title(title)
    if not form:
        return []
    
    return form.get("file_links", [])


@mcp.tool()
def library_forms_search_by_file_type(file_type: str) -> List[Dict]:
    """Search forms by file type.
    
    Find all forms that have files in a specific format.
    
    Args:
        file_type (str): File type to search for.
                        Options: "PDF", "DOCX", "DOC", "ODT"
    
    Returns:
        List[Dict]: List of forms that have files in the specified format.
    """
    data = _load_forms_data()
    forms_data = data.get("data", [])
    
    file_type_upper = file_type.upper()
    results = []
    
    for form in forms_data:
        file_links = form.get("file_links", [])
        has_type = any(link.get("type") == file_type_upper for link in file_links)
        if has_type:
            results.append(form)
    
    return results


@mcp.tool()
def library_forms_get_contact_info(title: str) -> Optional[str]:
    """Get contact information for a specific form.
    
    Retrieves the contact person or department for questions about a form.
    
    Args:
        title (str): Form title (exact or partial match).
    
    Returns:
        str: Contact information if available, None otherwise.
    """
    form = library_forms_get_by_title(title)
    if not form:
        return None
    
    return form.get("contact")


@mcp.tool()
def library_forms_list_categories() -> Dict[int, List[str]]:
    """List all form categories by source key.
    
    Groups all forms by their source page key, showing the organization
    of forms across different service categories.
    
    Returns:
        Dict[int, List[str]]: Dictionary mapping source_key to list of form titles.
    """
    data = _load_forms_data()
    forms_data = data.get("data", [])
    
    categories = {}
    for form in forms_data:
        key = form.get("source_key")
        if key not in categories:
            categories[key] = []
        categories[key].append(form.get("title", ""))
    
    return categories


@mcp.tool()
def library_forms_get_metadata() -> Dict:
    """Get metadata information about the forms database.
    
    Returns information about when the data was last updated,
    total number of forms, and data source.
    
    Returns:
        Dict: Metadata containing:
            - 'last_updated': Last update timestamp
            - 'total_count': Total number of forms
            - 'data_source': Original data source URL
    """
    data = _load_forms_data()
    return data.get("metadata", {})


@mcp.tool()
def library_forms_search_advanced(
    keyword: Optional[str] = None,
    source_key: Optional[int] = None,
    file_type: Optional[str] = None,
    has_contact: Optional[bool] = None
) -> List[Dict]:
    """Advanced search with multiple filters.
    
    Search forms using multiple criteria simultaneously.
    All specified filters must match (AND logic).
    
    Args:
        keyword (str, optional): Keyword to search in title/description.
        source_key (int, optional): Source page key (101-108).
        file_type (str, optional): File type filter (PDF, DOCX, ODT).
        has_contact (bool, optional): Filter by whether contact info exists.
    
    Returns:
        List[Dict]: List of forms matching all specified criteria.
    """
    data = _load_forms_data()
    forms_data = data.get("data", [])
    results = forms_data
    
    # Apply keyword filter
    if keyword:
        results = _search_forms(keyword, results)
    
    # Apply source_key filter
    if source_key is not None:
        results = [form for form in results if form.get("source_key") == source_key]
    
    # Apply file_type filter
    if file_type:
        file_type_upper = file_type.upper()
        filtered = []
        for form in results:
            file_links = form.get("file_links", [])
            has_type = any(link.get("type") == file_type_upper for link in file_links)
            if has_type:
                filtered.append(form)
        results = filtered
    
    # Apply has_contact filter
    if has_contact is not None:
        if has_contact:
            results = [form for form in results if form.get("contact")]
        else:
            results = [form for form in results if not form.get("contact")]
    
    return results


@mcp.tool()
def library_forms_get_statistics() -> Dict:
    """Get statistics about the forms database.
    
    Provides useful statistics including total forms, forms by category,
    file type distribution, and more.
    
    Returns:
        Dict: Statistics containing:
            - 'total_forms': Total number of forms
            - 'forms_by_key': Count of forms per source key
            - 'forms_with_contact': Number of forms with contact info
            - 'file_type_counts': Count of forms by file type availability
            - 'total_files': Total number of downloadable files
    """
    data = _load_forms_data()
    forms_data = data.get("data", [])
    
    # Count by source key
    forms_by_key = {}
    for form in forms_data:
        key = form.get("source_key")
        forms_by_key[key] = forms_by_key.get(key, 0) + 1
    
    # Count forms with contact
    forms_with_contact = sum(1 for form in forms_data if form.get("contact"))
    
    # Count file types
    file_type_counts = {}
    total_files = 0
    for form in forms_data:
        file_links = form.get("file_links", [])
        total_files += len(file_links)
        for link in file_links:
            ftype = link.get("type")
            if ftype:
                file_type_counts[ftype] = file_type_counts.get(ftype, 0) + 1
    
    return {
        "total_forms": len(forms_data),
        "forms_by_key": forms_by_key,
        "forms_with_contact": forms_with_contact,
        "file_type_counts": file_type_counts,
        "total_files": total_files
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
