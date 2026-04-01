#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Form Template Generator - 自動生成表格填寫模板

此模組提供 PDF 表單分析功能，使用 PaddleOCR 進行表格識別，
並使用 Claude AI 生成表單欄位填寫模板 JSON。

Usage:
    uv run python form_tools/form_template_generator.py <pdf_path>
"""

import os
import json
import shutil
import cv2
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from pathlib import Path
from typing import List, Tuple, Dict, Any, Optional
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from claude-mcp-project
ENV_FILE = Path("../claude-mcp-project/.env")
if ENV_FILE.exists():
    load_dotenv(ENV_FILE)

# Check required packages
try:
    import fitz  # PyMuPDF
except ImportError:
    raise ImportError("請安裝 pymupdf: uv add pymupdf")

try:
    from anthropic import Anthropic
except ImportError:
    raise ImportError("請安裝 anthropic: uv add anthropic")

# Directory paths
BASE_DIR = Path(__file__).resolve().parent.parent
FORM_TOOLS_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "forms"
TEMPLATES_DIR = DATA_DIR / "templates"
PROMPT_FILE = FORM_TOOLS_DIR / "form_template_prompt.txt"
FORM_TEMPLATES_JSON = DATA_DIR / "form_templates.json"

# Claude model (hardcoded)
CLAUDE_MODEL = "claude-opus-4-5"

# Font path for Chinese characters
FONT_PATH = Path("/user_data/SourceHanSansTC-Normal.otf")

# Colors for bounding box visualization (RGB)
COLORS_RGB = [
    (255, 0, 0),     # 紅色
    (0, 255, 0),     # 綠色
    (0, 0, 255),     # 藍色
    (255, 255, 0),   # 黃色
    (255, 0, 255),   # 洋紅
    (0, 255, 255),   # 青色
    (255, 128, 0),   # 橙色
    (128, 0, 255),   # 紫色
]

# Ensure directories exist
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)


def _load_claude_prompt() -> str:
    """Load Claude prompt from external file."""
    if not PROMPT_FILE.exists():
        raise FileNotFoundError(f"Prompt 檔案不存在: {PROMPT_FILE}")
    with open(PROMPT_FILE, "r", encoding="utf-8") as f:
        return f.read()


def _get_output_dir(pdf_path: str) -> Path:
    """Get output directory, replacing ./output with project templates dir."""
    pdf_name = Path(pdf_path).stem
    
    # Always use project templates directory
    return TEMPLATES_DIR / pdf_name


def _to_str_int(val: float) -> str:
    """Convert float to string integer."""
    return str(int(val))


def _is_text_in_cell(cell_box: Tuple, text_box: Tuple, tolerance: int = 2) -> bool:
    """Check if text_box is completely contained within cell_box."""
    cx1, cy1, cx2, cy2 = cell_box
    tx1, ty1, tx2, ty2 = text_box
    
    # Normalize coordinates
    cx1, cx2 = min(cx1, cx2), max(cx1, cx2)
    cy1, cy2 = min(cy1, cy2), max(cy1, cy2)
    tx1, tx2 = min(tx1, tx2), max(tx1, tx2)
    ty1, ty2 = min(ty1, ty2), max(ty1, ty2)
    
    return (tx1 >= cx1 - tolerance and 
            tx2 <= cx2 + tolerance and 
            ty1 >= cy1 - tolerance and 
            ty2 <= cy2 + tolerance)


def pdf_to_numpy_array(pdf_path: str, dpi: int = 72) -> Tuple[List[np.ndarray], List[List[float]]]:
    """Convert PDF to numpy arrays (OpenCV format)."""
    doc = fitz.open(pdf_path)
    pdf_sizes = []
    imgs = []
    
    for page in doc:
        pdf_w, pdf_h = page.rect.width, page.rect.height
        
        mat = fitz.Matrix(dpi/72, dpi/72)
        pix = page.get_pixmap(matrix=mat)
        
        img_data = np.frombuffer(pix.samples, dtype=np.uint8)
        img_data = img_data.reshape(pix.h, pix.w, pix.n)
        
        if pix.n >= 3:
            img = cv2.cvtColor(img_data, cv2.COLOR_RGB2BGR)
        else:
            img = cv2.cvtColor(img_data, cv2.COLOR_GRAY2BGR)
        
        imgs.append(img)
        pdf_sizes.append([pdf_h, pdf_w])
    
    doc.close()
    return imgs, pdf_sizes


def run_ocr(pdf_path: str, output_dir: Path, pdf_sizes: List[List[float]]) -> List[Dict]:
    """Run PaddleOCR on PDF and save results."""
    try:
        from paddleocr import PPStructureV3
    except ImportError:
        raise ImportError("請安裝 paddleocr 和 paddlepaddle: pip install paddleocr paddlepaddle")
    
    pipeline = PPStructureV3(use_doc_unwarping=False)
    output = pipeline.predict(input=pdf_path)
    
    ocr_results_path = output_dir / "ocr_results"
    ocr_results_path.mkdir(parents=True, exist_ok=True)
    
    markdown_list = []
    markdown_images = []
    ocr_sizes = []
    
    for index, res in enumerate(output):
        ocr_h = res['doc_preprocessor_res']['input_img'].shape[0]
        ocr_w = res['doc_preprocessor_res']['input_img'].shape[1]
        ocr_sizes.append([ocr_h, ocr_w])
        
        res.save_to_json(save_path=ocr_results_path)
        
        md_info = res.markdown
        if index != len(output) - 1:
            md_info['markdown_texts'] += '<br> <div STYLE="page-break-after: always;"></div> <br>'
        
        markdown_list.append(md_info)
        markdown_images.append(md_info.get("markdown_images", {}))
        
        print(f"第{index+1}頁 OCR 尺寸 (高,寬): {ocr_h, ocr_w}")
    
    # Save markdown to output_dir (same level as template.json)
    markdown_texts = pipeline.concatenate_markdown_pages(markdown_list)
    mkd_file_path = output_dir / "OCR_text.md"
    with open(mkd_file_path, "w", encoding="utf-8") as f:
        f.write(markdown_texts)
    
    # Save markdown images
    for item in markdown_images:
        if item:
            for path, image in item.items():
                file_path = ocr_results_path / path
                file_path.parent.mkdir(parents=True, exist_ok=True)
                image.save(file_path)
    
    # Update OCR JSON files with size info
    for ocr_json_file in ocr_results_path.glob("*.json"):
        with open(ocr_json_file, 'r', encoding='utf-8') as file:
            data = json.load(file)
        
        index = data['page_index']
        data['ocr_page_height'] = ocr_sizes[index][0]
        data['ocr_page_width'] = ocr_sizes[index][1]
        data['pdf_page_height'] = pdf_sizes[index][0]
        data['pdf_page_width'] = pdf_sizes[index][1]
        
        with open(ocr_json_file, 'w', encoding='utf-8') as file:
            json.dump(data, file, ensure_ascii=False, indent=4)
    
    return list(ocr_results_path.glob("*.json"))


def process_ocr_results(ocr_json_files: List[Path]) -> Tuple[List[int], List[List[Dict]], List[List[Dict]]]:
    """Process OCR JSON files and extract box/text info."""
    page_numbers = []
    box_infos = []
    text_infos = []
    
    for json_file_path in ocr_json_files:
        with open(json_file_path, 'r', encoding='utf-8') as file:
            ocr_res = json.load(file)
        
        if 'table_res_list' not in ocr_res or not ocr_res['table_res_list']:
            print(f"👉 檔案 {json_file_path.name} 中沒有表格資料，跳過處理。")
            continue
        
        page_index = ocr_res['page_index']
        ocr_h = ocr_res['ocr_page_height']
        ocr_w = ocr_res['ocr_page_width']
        pdf_h = ocr_res['pdf_page_height']
        pdf_w = ocr_res['pdf_page_width']
        
        h_ratio = ocr_h / pdf_h
        w_ratio = ocr_w / pdf_w
        
        box_lists = []
        text_lists = []
        text_locations = []
        
        for table_res in ocr_res['table_res_list']:
            box_list = table_res["cell_box_list"]
            box_list = [[_to_str_int(box[0]/w_ratio), _to_str_int(pdf_h - box[1]/h_ratio),
                        _to_str_int(box[2]/w_ratio), _to_str_int(pdf_h - box[3]/h_ratio)] 
                       for box in box_list]
            box_lists.append(box_list)
            
            text_list = table_res["table_ocr_pred"]["rec_texts"]
            text_lists.append(text_list)
            
            text_location = table_res["table_ocr_pred"]["rec_boxes"]
            text_location = [[_to_str_int(box[0]/w_ratio), _to_str_int(pdf_h - box[1]/h_ratio),
                             _to_str_int(box[2]/w_ratio), _to_str_int(pdf_h - box[3]/h_ratio)] 
                            for box in text_location]
            text_locations.append(text_location)
        
        # Process boxes and texts
        boxes_info_all_tables = []
        text_info_all_tables = []
        tolerance = 2
        
        for table_idx, (box_list, text_list, text_locs) in enumerate(zip(box_lists, text_lists, text_locations)):
            for box in box_list:
                cx1, cy1, cx2, cy2 = map(int, box)
                cell_box_coords = (cx1, cy1, cx2, cy2)
                
                box_dict = {
                    'x_tl': cx1, 'y_tl': cy1,
                    'x_br': cx2, 'y_br': cy2,
                    'label': ''
                }
                
                for idx, text_box in enumerate(text_locs):
                    tx1, ty1, tx2, ty2 = map(int, text_box)
                    text_box_coords = (tx1, ty1, tx2, ty2)
                    
                    if _is_text_in_cell(cell_box_coords, text_box_coords, tolerance):
                        box_dict['label'] += text_list[idx] + ','
                
                box_dict['label'] = box_dict['label'].strip(',')
                boxes_info_all_tables.append(box_dict)
            
            for idx, loc in enumerate(text_locs):
                tx1, ty1, tx2, ty2 = map(int, loc)
                text_dict = {
                    'x_tl': tx1, 'y_tl': ty1,
                    'x_br': tx2, 'y_br': ty2,
                    'text': text_list[idx]
                }
                text_info_all_tables.append(text_dict)
        
        # Save processed info back to JSON
        ocr_res['boxes_info'] = boxes_info_all_tables
        ocr_res['texts_info'] = text_info_all_tables
        
        with open(json_file_path, 'w', encoding='utf-8') as file:
            json.dump(ocr_res, file, indent=4, ensure_ascii=False)
        
        page_numbers.append(page_index)
        box_infos.append(boxes_info_all_tables)
        text_infos.append(text_info_all_tables)
    
    # Sort by page number
    if page_numbers:
        sorted_data = sorted(zip(page_numbers, box_infos, text_infos), key=lambda x: x[0])
        page_numbers, box_infos, text_infos = zip(*sorted_data)
        return list(page_numbers), list(box_infos), list(text_infos)
    
    return [], [], []


def generate_template_with_claude(
    page_numbers: List[int],
    box_infos: List[List[Dict]],
    text_infos: List[List[Dict]]
) -> str:
    """Use Claude AI to generate form template JSON."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError("請設定 ANTHROPIC_API_KEY 環境變數")
    
    # Build data prompt
    data_prompt = ""
    for pn, bi, ti in zip(page_numbers, box_infos, text_infos):
        data_prompt += f"page_number {pn}\nbox_list: {bi}\ntext_list: {ti}\n"
    
    prompt = _load_claude_prompt() + f"\n\n**OCR 原始數據**:\n{data_prompt}"
    
    client = Anthropic(api_key=api_key)
    
    full_response = ""
    with client.messages.stream(
        model=CLAUDE_MODEL,
        max_tokens=32767,
        messages=[{"role": "user", "content": prompt}]
    ) as stream:
        print("--- 開始生成模板 ---")
        for text in stream.text_stream:
            print(text, end="", flush=True)
            full_response += text
        print("\n--- 生成完成 ---")
    
    # Clean response
    response_text = full_response.strip()
    if response_text.startswith("```json"):
        response_text = response_text.split("```json")[1].split("```")[0].strip()
    elif response_text.startswith("```"):
        response_text = response_text.split("```")[1].split("```")[0].strip()
    
    return response_text


def generate_form_template(
    pdf_path: str,
    skip_ocr: bool = False
) -> Path:
    """
    Generate form template JSON from PDF file.
    
    Args:
        pdf_path: Path to the PDF file
        skip_ocr: If True, skip OCR and use existing results
    
    Returns:
        Path to the generated template JSON file
    """
    pdf_path = Path(pdf_path).resolve()
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF 檔案不存在: {pdf_path}")
    
    pdf_name = pdf_path.stem
    output_dir = _get_output_dir(str(pdf_path))
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"📄 處理 PDF: {pdf_name}")
    print(f"📁 輸出目錄: {output_dir}")
    
    ocr_results_path = output_dir / "ocr_results"
    
    if not skip_ocr or not ocr_results_path.exists():
        # Step 1: Convert PDF to images
        print("\n🔄 Step 1: 轉換 PDF 為圖片...")
        img_arrays, pdf_sizes = pdf_to_numpy_array(str(pdf_path), dpi=72)
        
        # Save images
        pdf_imgs_path = output_dir / "pdf_imgs"
        pdf_imgs_path.mkdir(parents=True, exist_ok=True)
        for index, img_array in enumerate(img_arrays):
            save_path = pdf_imgs_path / f"{pdf_name}_{index}.png"
            cv2.imwrite(str(save_path), img_array)
            print(f"  ✅ 儲存圖片: {save_path.name}")
        
        # Step 2: Run OCR
        print("\n🔄 Step 2: 執行 OCR...")
        ocr_json_files = run_ocr(str(pdf_path), output_dir, pdf_sizes)
    else:
        print("\n⏭️ 跳過 OCR，使用現有結果...")
        ocr_json_files = list(ocr_results_path.glob("*.json"))
        
        # Load PDF sizes from existing JSON
        pdf_sizes = []
        for jf in sorted(ocr_json_files):
            with open(jf, 'r', encoding='utf-8') as f:
                data = json.load(f)
                pdf_sizes.append([data.get('pdf_page_height', 0), data.get('pdf_page_width', 0)])
    
    # Step 3: Process OCR results
    print("\n🔄 Step 3: 處理 OCR 結果...")
    page_numbers, box_infos, text_infos = process_ocr_results(ocr_json_files)
    
    if not page_numbers:
        raise ValueError("沒有偵測到表格，無法生成模板")
    
    # Step 4: Generate template with Claude
    print("\n🔄 Step 4: 使用 Claude 生成模板...")
    template_json = generate_template_with_claude(
        page_numbers, box_infos, text_infos
    )
    
    # Save template
    output_json_path = output_dir / "template.json"
    with open(output_json_path, "w", encoding="utf-8") as f:
        f.write(template_json)
    
    print(f"\n✅ 模板已儲存至: {output_json_path}")
    
    # Step 5: Copy original PDF
    original_pdf_path = output_dir / "original.pdf"
    shutil.copy2(pdf_path, original_pdf_path)
    print(f"📋 已複製原始 PDF: {original_pdf_path}")
    
    # Step 6: Generate visualization
    print("\n🔄 Step 5: 生成視覺化圖片...")
    try:
        visualize_template(output_json_path, output_dir)
    except Exception as e:
        print(f"⚠️ 視覺化生成失敗: {e}")
    
    # Step 7: Register template in form_templates.json
    print("\n🔄 Step 6: 註冊模板到 form_templates.json...")
    md_path = output_dir / "OCR_text.md"
    try:
        register_template_to_json(
            pdf_name=pdf_name,
            output_dir=output_dir,
            template_path=output_json_path,
            pdf_path_output=original_pdf_path,
            md_path=md_path
        )
    except Exception as e:
        print(f"⚠️ 模板註冊失敗: {e}")
    
    return output_json_path


def generate_template_metadata_with_claude(md_content: str, pdf_name: str) -> Dict:
    """
    Use Claude AI to generate template metadata from OCR markdown content.
    
    Args:
        md_content: The OCR markdown content of the PDF
        pdf_name: The name of the PDF file
    
    Returns:
        Dictionary containing id, description, keywords, category, department, contact_email
    """
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError("請設定 ANTHROPIC_API_KEY 環境變數")
    
    prompt = f"""請根據以下表單內容，分析並生成表單的元資料。請以 JSON 格式回覆，包含以下欄位：

1. id: 表單的唯一識別碼（英文小寫，用底線連接，例如 "nchu_leave_application"）
2. description: 表單的用途描述（中文，約 30-50 字，說明這份表單的用途、使用時機）
3. keywords: 相關關鍵字陣列（中文，5-8 個關鍵字，用於搜尋）
4. category: 分類（academic/administrative/financial...等等）
5. department: 負責單位（根據表單內容推測，例如「註冊組」、「教務處」等）
6. contact_email: 聯絡信箱（如果表單中有提到，否則填空字串）

表單名稱：{pdf_name}

表單內容：
{md_content}

請只回覆 JSON，不要有其他文字說明。"""

    client = Anthropic(api_key=api_key)
    
    message = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}]
    )
    
    response_text = message.content[0].text.strip()
    
    # Clean response
    if response_text.startswith("```json"):
        response_text = response_text.split("```json")[1].split("```")[0].strip()
    elif response_text.startswith("```"):
        response_text = response_text.split("```")[1].split("```")[0].strip()
    
    return json.loads(response_text)


def register_template_to_json(
    pdf_name: str,
    output_dir: Path,
    template_path: Path,
    pdf_path_output: Path,
    md_path: Path
) -> None:
    """
    Register a new template to form_templates.json.
    
    Args:
        pdf_name: Name of the PDF file (without extension)
        output_dir: Output directory for the template
        template_path: Path to the generated template.json
        pdf_path_output: Path to the copied original.pdf
        md_path: Path to the OCR_text.md file
    """
    # Read markdown content
    if not md_path.exists():
        print(f"⚠️ 找不到 MD 檔案: {md_path}，跳過元資料生成")
        return
    
    with open(md_path, 'r', encoding='utf-8') as f:
        md_content = f.read()
    
    # Generate metadata with Claude
    print("  📝 使用 Claude 分析表單內容...")
    metadata = generate_template_metadata_with_claude(md_content, pdf_name)
    
    # Calculate relative paths from DATA_DIR
    rel_template_path = template_path.relative_to(DATA_DIR)
    rel_pdf_path = pdf_path_output.relative_to(DATA_DIR)
    rel_md_path = md_path.relative_to(DATA_DIR)
    
    # Build new entry
    new_entry = {
        "id": metadata.get("id", pdf_name.lower().replace(" ", "_").replace("-", "_")),
        "name": pdf_name,
        "description": metadata.get("description", ""),
        "keywords": metadata.get("keywords", []),
        "category": metadata.get("category", "other"),
        "department": metadata.get("department", ""),
        "template_path": str(rel_template_path),
        "pdf_path": str(rel_pdf_path),
        "md_path": str(rel_md_path),
        "contact_email": metadata.get("contact_email", ""),
        "created_at": datetime.now().strftime("%Y-%m-%d")
    }
    
    # Load existing form_templates.json
    if FORM_TEMPLATES_JSON.exists():
        with open(FORM_TEMPLATES_JSON, 'r', encoding='utf-8') as f:
            templates_data = json.load(f)
    else:
        templates_data = {"forms": []}
    
    # Check if template already exists (by id or name)
    existing_ids = {form["id"] for form in templates_data["forms"]}
    existing_names = {form["name"] for form in templates_data["forms"]}
    
    if new_entry["id"] in existing_ids:
        print(f"  ⚠️ ID '{new_entry['id']}' 已存在，更新現有記錄")
        for i, form in enumerate(templates_data["forms"]):
            if form["id"] == new_entry["id"]:
                templates_data["forms"][i] = new_entry
                break
    elif pdf_name in existing_names:
        print(f"  ⚠️ 名稱 '{pdf_name}' 已存在，更新現有記錄")
        for i, form in enumerate(templates_data["forms"]):
            if form["name"] == pdf_name:
                templates_data["forms"][i] = new_entry
                break
    else:
        templates_data["forms"].append(new_entry)
    
    # Save updated form_templates.json
    with open(FORM_TEMPLATES_JSON, 'w', encoding='utf-8') as f:
        json.dump(templates_data, f, ensure_ascii=False, indent=2)
    
    print(f"  ✅ 已註冊模板: {new_entry['id']}")
    print(f"     描述: {new_entry['description'][:50]}...")


def visualize_template(json_path: Path, output_dir: Path) -> None:
    """
    Generate visualization images with bounding boxes from template JSON.
    
    Args:
        json_path: Path to the template JSON file
        output_dir: Output directory containing pdf_imgs folder
    """
    # Load JSON template
    with open(json_path, 'r', encoding='utf-8') as f:
        form_data = json.load(f)
    
    if not form_data:
        print("⚠️ JSON 模板為空，跳過視覺化")
        return
    
    # Setup paths
    img_dir = output_dir / "pdf_imgs"
    vis_output_dir = output_dir / "output_debug_vis"
    vis_output_dir.mkdir(parents=True, exist_ok=True)
    
    pdf_stem = output_dir.name
    
    # Setup font
    zhfont = None
    if FONT_PATH.exists():
        try:
            zhfont = fm.FontProperties(fname=str(FONT_PATH))
        except Exception:
            print(f"⚠️ 無法載入字體 {FONT_PATH}，使用預設字體")
    
    # Process each page
    for page_data in form_data:
        page_num = page_data.get('PageNumber')
        if not page_num or 'fieldPositions' not in page_data:
            continue
        
        try:
            img_index = int(page_num)
            img_filename = f"{pdf_stem}_{img_index}.png"
            img_path = img_dir / img_filename
            
            _draw_bounding_boxes(page_data, img_path, vis_output_dir, zhfont)
        except ValueError:
            print(f"⚠️ PageNumber {page_num} 不是有效數字，跳過")
        except Exception as e:
            print(f"⚠️ 處理頁面 {page_num} 時發生錯誤: {e}")
    
    print(f"✅ 視覺化圖片已儲存至: {vis_output_dir}")


def _draw_bounding_boxes(
    page_data: Dict,
    img_path: Path,
    output_dir: Path,
    font_prop: Optional[Any]
) -> None:
    """
    Draw bounding boxes on a single page image.
    
    Args:
        page_data: Dictionary containing 'fields' and 'fieldPositions'
        img_path: Path to the image file
        output_dir: Output directory for visualization
        font_prop: Matplotlib font properties for Chinese text
    """
    page_num = page_data.get('PageNumber', 'N/A')
    
    # Read image
    img = cv2.imread(str(img_path))
    if img is None:
        print(f"⚠️ 找不到圖片: {img_path}")
        return
    
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    img_with_boxes = img_rgb.copy()
    img_height = img_with_boxes.shape[0]
    
    # Build field name to label mapping
    field_labels = {field['name']: field['label'] for field in page_data.get('fields', [])}
    boxes_info = []
    
    global_field_idx = 0
    for field_dict in page_data['fieldPositions']:
        for field_name, pos_data in field_dict.items():
            if not all(key in pos_data for key in ['x', 'y', 'width', 'height']):
                continue
            
            x = int(pos_data['x'])
            y = int(pos_data['y'])
            width = int(pos_data['width'])
            height = int(pos_data['height'])
            
            x2 = x + width
            y2 = y + height
            
            color_rgb = COLORS_RGB[global_field_idx % len(COLORS_RGB)]
            global_field_idx += 1
            
            # Convert PDF coordinates to OpenCV coordinates
            y_cv = img_height - y2
            y2_cv = img_height - y
            
            cv2.rectangle(img_with_boxes, (x, y_cv), (x2, y2_cv), color_rgb, 2)
            
            label = field_labels.get(field_name, field_name)
            boxes_info.append({
                'x': x,
                'y': y_cv,
                'label': label,
                'color': tuple(c / 255.0 for c in color_rgb)
            })
    
    # Use matplotlib to render with Chinese text
    fig, ax = plt.subplots(figsize=(15, 20))
    ax.imshow(img_with_boxes)
    ax.axis('off')
    ax.set_title(f'Page {page_num} Fields with Bounding Boxes', fontsize=16)
    
    for box in boxes_info:
        text_kwargs = {
            'fontsize': 10,
            'color': 'black',
            'bbox': dict(boxstyle='round,pad=0.3', facecolor=box['color'], edgecolor='none', alpha=0.8),
            'verticalalignment': 'bottom'
        }
        if font_prop:
            text_kwargs['fontproperties'] = font_prop
        ax.text(box['x'], box['y'] - 5, box['label'], **text_kwargs)
    
    plt.tight_layout()
    output_image_path = output_dir / f'page_{page_num}_boxes.png'
    plt.savefig(output_image_path, bbox_inches='tight', dpi=144)
    plt.close(fig)
    
    print(f"  ✅ 頁面 {page_num}: 已繪製 {global_field_idx} 個欄位框")


def main():
    """Command line interface."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="從 PDF 表單生成填寫模板 JSON",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
範例:
  uv run python form_tools/form_template_generator.py /path/to/form.pdf
  uv run python form_tools/form_template_generator.py /path/to/form.pdf --skip-ocr
        """
    )
    parser.add_argument("pdf_path", help="PDF 檔案路徑")
    parser.add_argument("--skip-ocr", action="store_true", help="跳過 OCR，使用現有結果")
    
    args = parser.parse_args()
    
    try:
        output_path = generate_form_template(
            args.pdf_path,
            skip_ocr=args.skip_ocr
        )
        print(f"\n🎉 完成！模板路徑: {output_path}")
    except Exception as e:
        print(f"\n❌ 錯誤: {e}")
        raise


if __name__ == "__main__":
    main()
