#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FastMCP tools for form filling functionality.

This module provides tools for:
1. Searching available form templates
2. Getting form field requirements
3. Filling PDF forms with user data
4. Generating download links for filled forms
"""

import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Any
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("nchu_form_filler")

# Directory paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "forms"
TEMPLATES_DIR = DATA_DIR / "templates"
FILLED_DIR = DATA_DIR / "filled"
FORM_CATALOG_FILE = DATA_DIR / "form_templates.json"

# Ensure directories exist
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
FILLED_DIR.mkdir(parents=True, exist_ok=True)


def _insert_mixed_text(page, point, text: str, fontsize: int, color=(0, 0, 0)):
    """Insert text with mixed CJK and ASCII characters using appropriate fonts.
    
    Uses 'china-t' for CJK characters and 'helv' for ASCII to avoid fullwidth issue.
    """
    # Pattern to split text into CJK and non-CJK segments
    # CJK ranges: Chinese, Japanese, Korean characters
    cjk_pattern = re.compile(r'([\u4e00-\u9fff\u3400-\u4dbf\u3000-\u303f\uff00-\uffef]+)')
    
    segments = cjk_pattern.split(text)
    x, y = point
    
    for segment in segments:
        if not segment:
            continue
        
        # Check if segment contains CJK characters
        if cjk_pattern.match(segment):
            font = "china-t"
            # CJK characters are wider
            char_width = fontsize * 1.0
        else:
            font = "helv"
            # ASCII characters are narrower
            char_width = fontsize * 0.5
        
        page.insert_text((x, y), segment, fontname=font, fontsize=fontsize, color=color)
        x += len(segment) * char_width


def _load_form_catalog() -> Dict:
    """Load form templates catalog."""
    if not FORM_CATALOG_FILE.exists():
        return {"forms": []}
    
    with open(FORM_CATALOG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _load_form_template(template_path: str) -> Optional[List[Dict]]:
    """Load form template JSON with field definitions and positions."""
    full_path = DATA_DIR / template_path
    if not full_path.exists():
        return None
    
    with open(full_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _load_form_description(md_path: str) -> Optional[str]:
    """Load form description from markdown file."""
    full_path = DATA_DIR / md_path
    if not full_path.exists():
        return None
    
    with open(full_path, "r", encoding="utf-8") as f:
        return f.read()


@mcp.tool()
def form_search_templates(query: str) -> List[Dict]:
    """Search for available form templates by keyword.
    
    This tool searches through all available form templates to find forms
    matching the user's needs. Use this when the user mentions filling out
    forms, applications, or official documents.
    
    Args:
        query (str): Search keyword (supports Chinese characters).
                    Examples: "校學士", "學位申請", "計畫書", "跨領域"
    
    Returns:
        List[Dict]: List of matching form templates, each containing:
            - 'id': Unique form identifier
            - 'name': Form name
            - 'description': Brief description of the form's purpose
            - 'keywords': Related keywords
            - 'category': Form category (academic, administrative, etc.)
            - 'department': Responsible department
            - 'contact_email': Contact email for inquiries
    
    Example:
        form_search_templates("校學士")
        # Returns forms related to university bachelor's degree applications
    """
    catalog = _load_form_catalog()
    forms = catalog.get("forms", [])
    query_lower = query.lower()
    
    results = []
    for form in forms:
        # Search in name, description, keywords
        name = form.get("name", "").lower()
        description = form.get("description", "").lower()
        keywords = [k.lower() for k in form.get("keywords", [])]
        
        if (query_lower in name or 
            query_lower in description or 
            any(query_lower in k for k in keywords)):
            results.append({
                "id": form.get("id"),
                "name": form.get("name"),
                "description": form.get("description"),
                "keywords": form.get("keywords"),
                "category": form.get("category"),
                "department": form.get("department"),
                "contact_email": form.get("contact_email")
            })
    
    return results


@mcp.tool()
def form_list_all_templates() -> List[Dict]:
    """List all available form templates.
    
    Returns a complete list of all form templates that can be filled out.
    Use this to show users what forms are available.
    
    Returns:
        List[Dict]: All available form templates with basic info:
            - 'id': Form identifier
            - 'name': Form name
            - 'description': Form description
            - 'category': Form category
            - 'department': Responsible department
    """
    catalog = _load_form_catalog()
    forms = catalog.get("forms", [])
    
    return [{
        "id": form.get("id"),
        "name": form.get("name"),
        "description": form.get("description"),
        "category": form.get("category"),
        "department": form.get("department")
    } for form in forms]


@mcp.tool()
def form_get_template_details(form_id: str) -> Optional[Dict]:
    """Get detailed information about a specific form template.
    
    Retrieves comprehensive information about a form including its
    description, contact information, and overview of required fields.
    
    Args:
        form_id (str): The unique identifier of the form template.
                      Example: "nchu_uib_application"
    
    Returns:
        Dict: Detailed form information including:
            - 'id': Form identifier
            - 'name': Form name
            - 'description': Detailed description
            - 'department': Responsible department
            - 'contact_email': Contact for inquiries
            - 'form_overview': OCR content of the form (markdown format)
            - 'total_pages': Number of pages in the form
        Returns None if form not found.
    """
    catalog = _load_form_catalog()
    forms = catalog.get("forms", [])
    
    for form in forms:
        if form.get("id") == form_id:
            # Load markdown description
            md_content = None
            if form.get("md_path"):
                md_content = _load_form_description(form.get("md_path"))
            
            # Load template to get page count
            template = None
            total_pages = 0
            if form.get("template_path"):
                template = _load_form_template(form.get("template_path"))
                if template:
                    total_pages = len(template)
            
            return {
                "id": form.get("id"),
                "name": form.get("name"),
                "description": form.get("description"),
                "department": form.get("department"),
                "contact_email": form.get("contact_email"),
                "form_overview": md_content,
                "total_pages": total_pages
            }
    
    return None


@mcp.tool()
def form_get_required_fields(form_id: str, page_number: Optional[int] = None) -> Dict:
    """Get all fields that need to be filled in a form.
    
    Returns a structured list of all fields required to complete the form,
    including field names, labels, types, and whether they are required.
    Use this to understand what information needs to be collected from the user.
    
    Args:
        form_id (str): The unique identifier of the form template.
        page_number (int, optional): Specific page number to get fields for.
                                    If not provided, returns all pages.
    
    Returns:
        Dict: Field information containing:
            - 'form_id': Form identifier
            - 'form_name': Form name
            - 'pages': List of page objects, each containing:
                - 'page_number': Page number
                - 'fields': List of field definitions with:
                    - 'name': Field name (used for filling)
                    - 'label': Human-readable label
                    - 'type': Field type (text, checkbox, etc.)
                    - 'required': Whether the field is required
                    - 'question': Question to ask user for this field
                    - 'options': Options for checkbox/select fields
    """
    catalog = _load_form_catalog()
    forms = catalog.get("forms", [])
    
    target_form = None
    for form in forms:
        if form.get("id") == form_id:
            target_form = form
            break
    
    if not target_form:
        return {"error": f"Form not found: {form_id}"}
    
    template = _load_form_template(target_form.get("template_path", ""))
    if not template:
        return {"error": f"Template not found for form: {form_id}"}
    
    pages = []
    for page_data in template:
        page_num = int(page_data.get("PageNumber", 0))
        
        if page_number is not None and page_num != page_number:
            continue
        
        fields = page_data.get("fields", [])
        pages.append({
            "page_number": page_num,
            "fields": fields
        })
    
    return {
        "form_id": form_id,
        "form_name": target_form.get("name"),
        "pages": pages
    }


@mcp.tool()
def form_get_fill_instructions(form_id: str) -> Dict:
    """Get detailed instructions for filling a form, including exact field names and expected values.
    
    This tool returns a structured guide showing:
    - All field names that must be used in field_data
    - The expected value format for each field type
    - Example field_data JSON for calling form_fill_pdf
    
    IMPORTANT: Agent should call this tool before form_fill_pdf to understand
    the exact field names and value formats required.
    
    Args:
        form_id (str): The unique identifier of the form template.
    
    Returns:
        Dict: Fill instructions containing:
            - 'form_id': Form identifier
            - 'form_name': Form name
            - 'field_instructions': List of field instructions with:
                - 'name': Exact field name to use in field_data
                - 'label': Human-readable label
                - 'type': Field type (text/checkbox/radio/multiselect)
                - 'required': Whether the field is required
                - 'value_format': Description of expected value format
                - 'example_value': Example value to use
            - 'example_field_data': Complete example JSON for form_fill_pdf
    """
    catalog = _load_form_catalog()
    forms = catalog.get("forms", [])
    
    target_form = None
    for form in forms:
        if form.get("id") == form_id:
            target_form = form
            break
    
    if not target_form:
        return {"error": f"Form not found: {form_id}"}
    
    template = _load_form_template(target_form.get("template_path", ""))
    if not template:
        return {"error": f"Template not found for form: {form_id}"}
    
    field_instructions = []
    example_field_data = {}
    
    for page_data in template:
        for field in page_data.get("fields", []):
            field_name = field.get("name", "")
            field_type = field.get("type", "text")
            field_label = field.get("label", "")
            field_required = field.get("required", False)
            field_options = field.get("options", [])
            
            # Determine value format and example based on type
            if field_type == "text":
                value_format = "字串，直接填入文字內容"
                example_value = f"(請填入{field_label})"
            elif field_type == "checkbox":
                value_format = "字串，填入 '是' 表示勾選，填入 '' 或 '否' 表示不勾選"
                example_value = "是"
            elif field_type == "radio":
                option_str = field_options[0] if field_options else "選項值"
                value_format = f"字串，填入選項值 '{option_str}' 表示選中，填入 '' 表示不選"
                example_value = option_str if field_options else ""
            elif field_type == "multiselect":
                value_format = "字串，填入任意非空值表示選中，填入 '' 表示不選"
                example_value = "是"
            else:
                value_format = "字串"
                example_value = ""
            
            field_instructions.append({
                "name": field_name,
                "label": field_label,
                "type": field_type,
                "required": field_required,
                "options": field_options,
                "value_format": value_format,
                "example_value": example_value
            })
            
            # Build example field_data
            if field_required:
                example_field_data[field_name] = example_value
            elif field_type in ("checkbox", "radio", "multiselect"):
                example_field_data[field_name] = ""  # Default to unchecked
    
    return {
        "form_id": form_id,
        "form_name": target_form.get("name"),
        "instructions": "使用 form_fill_pdf 時，field_data 的 key 必須使用下列 'name' 欄位的值，value 依照 'value_format' 填入",
        "field_instructions": field_instructions,
        "example_field_data": example_field_data
    }


@mcp.tool()
def form_validate_data(form_id: str, field_data: Dict[str, Any]) -> Dict:
    """Validate user-provided data against form requirements.
    
    Checks if all required fields are provided and validates data types.
    Use this before filling the form to ensure all necessary data is collected.
    
    Args:
        form_id (str): The unique identifier of the form template.
        field_data (Dict[str, Any]): Dictionary mapping field names to values.
                                    Example: {"name": "張三", "studentId": "A12345678"}
    
    Returns:
        Dict: Validation result containing:
            - 'valid': Boolean indicating if all required fields are present
            - 'missing_fields': List of required fields not provided
            - 'provided_fields': List of fields that were provided
            - 'extra_fields': List of provided fields not in template
            - 'field_questions': Questions for missing required fields
    """
    catalog = _load_form_catalog()
    forms = catalog.get("forms", [])
    
    target_form = None
    for form in forms:
        if form.get("id") == form_id:
            target_form = form
            break
    
    if not target_form:
        return {"error": f"Form not found: {form_id}"}
    
    template = _load_form_template(target_form.get("template_path", ""))
    if not template:
        return {"error": f"Template not found for form: {form_id}"}
    
    # Collect all fields from all pages
    all_fields = {}
    for page_data in template:
        for field in page_data.get("fields", []):
            field_name = field.get("name")
            all_fields[field_name] = field
    
    # Check for required fields
    missing_fields = []
    field_questions = []
    for field_name, field_def in all_fields.items():
        if field_def.get("required", False):
            if field_name not in field_data or not field_data[field_name]:
                missing_fields.append(field_name)
                field_questions.append({
                    "field": field_name,
                    "label": field_def.get("label", field_name),
                    "question": field_def.get("question", f"請輸入{field_def.get('label', field_name)}"),
                    "type": field_def.get("type", "text"),
                    "options": field_def.get("options", [])
                })
    
    # Check for extra fields
    extra_fields = [k for k in field_data.keys() if k not in all_fields]
    
    # Check which fields were provided
    provided_fields = [k for k in field_data.keys() if k in all_fields]
    
    return {
        "valid": len(missing_fields) == 0,
        "missing_fields": missing_fields,
        "provided_fields": provided_fields,
        "extra_fields": extra_fields,
        "field_questions": field_questions
    }


@mcp.tool()
def form_fill_pdf(form_id: str, field_data: Dict[str, Any]) -> Dict:
    """Fill a PDF form with provided data and generate download link.
    
    Takes user-provided data and fills the PDF form template, then
    saves the filled form and provides a download link.
    
    Args:
        form_id (str): The unique identifier of the form template.
        field_data (Dict[str, Any]): Dictionary mapping field names to values.
                                    Example: {
                                        "name": "張三",
                                        "studentId": "A12345678",
                                        "department": "資訊科學與工程學系",
                                        "grade": "三年級",
                                        "email": "student@email.nchu.edu.tw",
                                        "phone": "0912345678"
                                    }
    
    Returns:
        Dict: Result containing:
            - 'success': Boolean indicating if filling was successful
            - 'download_path': Path to the filled PDF file
            - 'download_url': URL to download the filled PDF (if server configured)
            - 'filename': Name of the generated file
            - 'message': Status message
            - 'error': Error message if failed
    """
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return {
            "success": False,
            "error": "Required package not installed. Please run: uv add pymupdf"
        }
    
    catalog = _load_form_catalog()
    forms = catalog.get("forms", [])
    
    target_form = None
    for form in forms:
        if form.get("id") == form_id:
            target_form = form
            break
    
    if not target_form:
        return {"success": False, "error": f"Form not found: {form_id}"}
    
    # Load template
    template = _load_form_template(target_form.get("template_path", ""))
    if not template:
        return {"success": False, "error": f"Template not found for form: {form_id}"}
    
    # Get PDF path
    pdf_path = DATA_DIR / target_form.get("pdf_path", "")
    if not pdf_path.exists():
        return {"success": False, "error": f"PDF file not found: {pdf_path}"}
    
    try:
        # Open PDF with PyMuPDF
        doc = fitz.open(pdf_path)
        
        # Build field definitions lookup by name
        field_definitions = {}
        for page_data in template:
            for field in page_data.get("fields", []):
                field_definitions[field.get("name")] = field
        
        # Build field positions lookup by page (JSON uses 0-based page index)
        page_field_positions = {}
        for page_data in template:
            page_num = int(page_data.get("PageNumber", 0))
            positions = {}
            for pos_dict in page_data.get("fieldPositions", []):
                for field_name, pos_info in pos_dict.items():
                    positions[field_name] = pos_info
            page_field_positions[page_num] = positions
        
        # Process each page (page_idx is 0-based, matching JSON PageNumber)
        for page_idx in range(len(doc)):
            page = doc[page_idx]
            positions = page_field_positions.get(page_idx, {})
            page_height = page.rect.height
            
            if positions and field_data:
                for field_name, pos_info in positions.items():
                    # Get field definition to determine type
                    field_def = field_definitions.get(field_name, {})
                    field_type = field_def.get("type", "text")
                    
                    # Get value from field_data
                    value = field_data.get(field_name)
                    
                    if value is None:
                        continue
                    
                    x = pos_info.get("x", 0)
                    y = pos_info.get("y", 0)
                    width = pos_info.get("width", 100)
                    height = pos_info.get("height", 12)
                    special_text = pos_info.get("special_text", "")
                    position = pos_info.get("position", "")
                    
                    # Convert PDF coordinates (origin bottom-left) to PyMuPDF (origin top-left)
                    mupdf_top_y = page_height - y - height
                    
                    # For checkbox/radio/multiselect, use special_text for position calculation
                    # For text fields, use the actual value
                    if field_type in ("checkbox", "radio", "multiselect") and special_text:
                        text_to_render = special_text
                    else:
                        text_to_render = str(value)
                    
                    font_size = 10
                    estimated_text_width = sum(
                        font_size if ord(c) > 127 else font_size * 0.5 
                        for c in text_to_render
                    )
                    
                    padding = 2
                    
                    # Calculate horizontal position
                    if position in ("top-right", "right-center", "right-bottom", "bottom-right"):
                        text_x = x + width - estimated_text_width - padding
                    elif position in ("top-center", "center", "bottom"):
                        text_x = x + (width - estimated_text_width) / 2
                    else:
                        text_x = x + padding
                    
                    # Calculate vertical position (PyMuPDF text y is baseline)
                    if position in ("top-left", "top-center", "top-right"):
                        text_y = mupdf_top_y + font_size + padding
                    elif position in ("left-bottom", "bottom-left", "bottom", "right-bottom", "bottom-right"):
                        text_y = mupdf_top_y + height - padding
                    else:
                        text_y = mupdf_top_y + (height + font_size) / 2
                    
                    font_name = "china-t"
                    
                    # Handle field based on type
                    if field_type in ("checkbox", "radio", "multiselect"):
                        # All selection types use special_text when checked/selected
                        if not special_text:
                            continue
                        
                        # Determine if this field should be marked
                        # Accept: True, "是", "yes", "true", "1", or any non-empty string
                        # Reject: False, "", "否", "no", "false", "0"
                        is_selected = False
                        if isinstance(value, bool):
                            is_selected = value
                        elif isinstance(value, str):
                            value_lower = value.lower().strip()
                            # Explicitly reject negative values
                            if value_lower in ["", "否", "no", "false", "0"]:
                                is_selected = False
                            else:
                                # Any other non-empty string is considered selected
                                is_selected = True
                        elif isinstance(value, list):
                            # For multiselect, check if any truthy value
                            is_selected = any(v for v in value)
                        
                        # Insert the symbol if selected
                        if is_selected:
                            page.insert_text(
                                (text_x, text_y),
                                special_text,
                                fontname=font_name,
                                fontsize=12,
                                color=(0, 0, 0)
                            )
                    else:
                        # text type - insert the value as text
                        text = str(value)
                        
                        # Adjust font size based on content length
                        font_size = 10
                        if len(text) > 50 and height > 50:
                            font_size = 9
                        elif len(text) > 100:
                            font_size = 8
                        
                        # Handle multi-line text for large text areas
                        if height > 50 and len(text) > 50:
                            chars_per_line = int(width / (font_size * 0.7))
                            lines = []
                            current_line = ""
                            
                            for char in text:
                                if char == '\n':
                                    lines.append(current_line)
                                    current_line = ""
                                elif len(current_line) >= chars_per_line:
                                    lines.append(current_line)
                                    current_line = char
                                else:
                                    current_line += char
                            
                            if current_line:
                                lines.append(current_line)
                            
                            # Draw lines from top to bottom
                            line_height = font_size + 4
                            current_y = mupdf_top_y + font_size + 2
                            for line in lines:
                                if current_y <= mupdf_top_y + height:
                                    _insert_mixed_text(
                                        page,
                                        (text_x + 2, current_y),
                                        line,
                                        fontsize=font_size,
                                        color=(0, 0, 0)
                                    )
                                    current_y += line_height
                        else:
                            _insert_mixed_text(
                                page,
                                (text_x, text_y),
                                text,
                                fontsize=font_size,
                                color=(0, 0, 0)
                            )
        
        # Generate output filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        output_filename = f"{form_id}_filled_{timestamp}_{unique_id}.pdf"
        output_path = FILLED_DIR / output_filename
        
        # Save filled PDF
        doc.save(output_path)
        doc.close()
        
        # Generate download URL for the API endpoint
        download_url = f"/api/download/forms/filled/{output_filename}"
        
        return {
            "success": True,
            "download_url": download_url,
            "filename": output_filename,
            "message": f"✅ 表單已成功填寫完成！\n\n📄 檔案名稱：{output_filename}\n\n📥 [點擊此處下載表單]({download_url})"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": f"Error filling PDF: {str(e)}"
        }


@mcp.tool()
def form_get_filled_forms() -> List[Dict]:
    """List all previously filled forms.
    
    Returns a list of all filled forms that have been generated,
    allowing users to access their previous submissions.
    
    Returns:
        List[Dict]: List of filled forms with:
            - 'filename': Name of the filled PDF
            - 'path': Full path to the file
            - 'created_at': File creation timestamp
            - 'size_kb': File size in KB
    """
    filled_forms = []
    
    if not FILLED_DIR.exists():
        return filled_forms
    
    for pdf_file in FILLED_DIR.glob("*.pdf"):
        stat = pdf_file.stat()
        filled_forms.append({
            "filename": pdf_file.name,
            "path": str(pdf_file),
            "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "size_kb": round(stat.st_size / 1024, 2)
        })
    
    # Sort by creation time, newest first
    filled_forms.sort(key=lambda x: x["created_at"], reverse=True)
    
    return filled_forms


@mcp.tool()
def form_delete_filled_form(filename: str) -> Dict:
    """Delete a previously filled form.
    
    Removes a filled form file from the server.
    
    Args:
        filename (str): Name of the file to delete.
    
    Returns:
        Dict: Result with 'success' boolean and 'message'.
    """
    file_path = FILLED_DIR / filename
    
    if not file_path.exists():
        return {"success": False, "message": f"File not found: {filename}"}
    
    if not str(file_path).startswith(str(FILLED_DIR)):
        return {"success": False, "message": "Invalid file path"}
    
    try:
        file_path.unlink()
        return {"success": True, "message": f"Successfully deleted: {filename}"}
    except Exception as e:
        return {"success": False, "message": f"Error deleting file: {str(e)}"}


@mcp.tool()
def form_interactive_fill(form_id: str, known_data: Optional[Dict[str, Any]] = None) -> Dict:
    """Start an interactive form filling session.
    
    This tool initiates an interactive session for filling a form.
    It validates any known data and returns questions for missing fields.
    
    Use this when:
    1. User wants to fill out a form
    2. You have some user information from context
    3. You need to know what additional information to collect
    
    Args:
        form_id (str): The unique identifier of the form template.
        known_data (Dict[str, Any], optional): Data already known about the user.
                                              Example: {"name": "張三", "email": "test@nchu.edu.tw"}
    
    Returns:
        Dict: Session information containing:
            - 'form_id': Form identifier
            - 'form_name': Form name
            - 'status': 'ready' if all required fields are filled, 'incomplete' otherwise
            - 'filled_fields': List of fields that have been filled
            - 'missing_required': List of required fields still needed
            - 'next_questions': List of questions to ask user for missing fields
            - 'can_submit': Boolean indicating if form is ready to generate
    
    Example workflow:
        1. Call form_interactive_fill("nchu_uib_application", {"name": "張三"})
        2. Get back list of missing fields and questions
        3. Ask user for missing information
        4. Call form_fill_pdf with complete data
    """
    if known_data is None:
        known_data = {}
    
    # Validate provided data
    validation = form_validate_data(form_id, known_data)
    
    if "error" in validation:
        return validation
    
    # Get form name
    catalog = _load_form_catalog()
    form_name = ""
    for form in catalog.get("forms", []):
        if form.get("id") == form_id:
            form_name = form.get("name", "")
            break
    
    # Determine status
    is_complete = validation.get("valid", False)
    missing_required = validation.get("missing_fields", [])
    field_questions = validation.get("field_questions", [])
    
    # Format next questions for the agent
    next_questions = []
    for q in field_questions[:5]:  # Limit to 5 questions at a time
        question_text = q.get("question", "")
        if q.get("options"):
            question_text += f" (選項: {', '.join(q['options'])})"
        next_questions.append({
            "field": q.get("field"),
            "label": q.get("label"),
            "question": question_text,
            "type": q.get("type")
        })
    
    return {
        "form_id": form_id,
        "form_name": form_name,
        "status": "ready" if is_complete else "incomplete",
        "filled_fields": validation.get("provided_fields", []),
        "missing_required": missing_required,
        "next_questions": next_questions,
        "remaining_questions": len(field_questions) - len(next_questions),
        "can_submit": is_complete
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
