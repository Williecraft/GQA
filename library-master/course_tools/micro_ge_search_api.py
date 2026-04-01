"""
中興大學微型通識課程(micro general education) MCP Server
提供課程查詢、修課規則查詢等功能
"""
from mcp.server.fastmcp import FastMCP
import json
from pathlib import Path
from typing import Optional

# 初始化 MCP server
mcp = FastMCP("nchu-mini-courses")

# 載入資料
DATA_DIR = Path(__file__).parent.parent / "data" / "courses"
RULE_DIR = Path(__file__).parent.parent / "data" / "rules"

try:
    courses_data = json.loads(
        (DATA_DIR / "1141_micro_ge_course_list.json").read_text(encoding="utf-8"))
except FileNotFoundError:
    raise RuntimeError(
        f"找不到課程列表檔案: {DATA_DIR / '1141_micro_ge_course_list.json'}")
except json.JSONDecodeError as e:
    raise RuntimeError(f"課程列表 JSON 格式錯誤: {e}")
try:
    rules_data = json.loads(
        (RULE_DIR / "1141_micro_ge_course_rules.json").read_text(encoding="utf-8"))
except FileNotFoundError:
    raise RuntimeError(
        f"找不到課程規則檔案: {RULE_DIR / '1141_micro_ge_course_rules.json'}")
except json.JSONDecodeError as e:
    raise RuntimeError(f"課程規則 JSON 格式錯誤: {e}")

# 建立課程索引以加速查詢
courses_index = {}
for category in courses_data["課程分類"]:
    for course in category["課程列表"]:
        course_id = course["課號"]
        courses_index[course_id] = {**course, "類別": category["類別"]}


@mcp.tool()
def micro_ge_course_search(
    keyword: Optional[str] = None,
    category: Optional[str] = None,
    course_id: Optional[str] = None
) -> dict:
    """
    搜尋微型通識課程

    Args:
        keyword: 關鍵字（搜尋課程名稱、教師、主題系列）
        category: 類別（從土地到餐桌、悠遊樂活、科技好好玩）
        course_id: 課程編號

    Returns:
        符合條件的課程列表
    """
    results = []

    # 依課號查詢
    if course_id:
        course = courses_index.get(course_id)
        if course:
            return {"課程數量": 1, "課程列表": [course]}
        return {"課程數量": 0, "課程列表": [], "訊息": f"找不到課號 {course_id}"}

    # 篩選課程
    for cat in courses_data["課程分類"]:
        # 類別過濾
        if category and category not in cat["類別"]:
            continue

        for course in cat["課程列表"]:
            # 關鍵字過濾
            if keyword:
                search_text = f"{course['單元名稱']} {course['授課教師']} {course['主題系列']}"
                if keyword.lower() not in search_text.lower():
                    continue

            results.append({**course, "類別": cat["類別"]})

    return {
        "課程數量": len(results),
        "課程列表": results
    }


@mcp.tool()
def micro_ge_get_courses_details(course_id: str) -> dict:
    """
    取得微型通識課程詳細資訊

    Args:
        course_id: 課程編號（如 2111, 3021）

    Returns:
        課程完整資訊
    """
    course = courses_index.get(course_id)
    if not course:
        return {"錯誤": f"找不到課號 {course_id} 的課程"}
    return course


@mcp.tool()
def micro_ge_get_courses_categories() -> dict:
    """
    取得所有微型通識課程類別統計

    Returns:
        各類別及其課程數量
    """
    categories = []
    for cat in courses_data["課程分類"]:
        categories.append({
            "類別": cat["類別"],
            "課程數量": len(cat["課程列表"])
        })

    return {
        "學期": courses_data["學期"],
        "課程總數": courses_data["課程總數"],
        "類別列表": categories
    }


@mcp.tool()
def micro_ge_get_courses_rules(topic: Optional[str] = None) -> dict:
    """
    查詢微型通識課程修課規則

    Args:
        topic: 規則主題（課程資訊、選課時段、適用對象、課程選修、成班原則、
               課務進行、課程退選、學分核發）

    Returns:
        修課規則內容
    """
    rules = rules_data.get("1141微型課程修課須知", {})

    if not topic:
        # 返回所有規則的標題
        return {
            "規則主題": list(rules.keys()),
            "說明": "請指定 topic 參數查詢具體規則內容"
        }

    # 模糊匹配主題
    for key, value in rules.items():
        if topic in key:
            return {
                "主題": key,
                "內容": value
            }

    return {
        "錯誤": f"找不到主題 '{topic}' 的規則",
        "可用主題": list(rules.keys())
    }


@mcp.tool()
def micro_ge_get_courses_schedule(course_id: str) -> dict:
    """
    查詢微型通識課程上課時間與地點

    Args:
        course_id: 課程編號

    Returns:
        課程時間、地點資訊
    """
    course = courses_index.get(course_id)
    if not course:
        return {"錯誤": f"找不到課號 {course_id} 的課程"}

    return {
        "課號": course["課號"],
        "課程名稱": course["單元名稱"],
        "上課日期": course["上課日期"],
        "週次": course["週次"],
        "節次": course["節次"],
        "上課時間": course["上課時間"],
        "上課地點": course["上課地點"],
        "注意事項": course["注意事項"]
    }


@mcp.tool()
def micro_ge_search_courses_by_teacher(teacher_name: str) -> dict:
    """
    依微型通識授課教師搜尋課程

    Args:
        teacher_name: 教師姓名（支援部分匹配）

    Returns:
        該教師授課的所有課程
    """
    results = []
    for course in courses_index.values():
        if teacher_name in course["授課教師"]:
            results.append(course)

    return {
        "教師": teacher_name,
        "課程數量": len(results),
        "課程列表": results
    }


@mcp.tool()
def micro_ge_get_courses_statistics() -> dict:
    """
    取得微型通識課程統計資訊

    Returns:
        課程統計摘要
    """
    # 統計各類別課程數
    category_stats = []
    for cat in courses_data["課程分類"]:
        category_stats.append({
            "類別": cat["類別"],
            "課程數": len(cat["課程列表"])
        })

    # 統計授課教師數（去重）
    teachers = set()
    for course in courses_index.values():
        if course["授課教師"]:
            teachers.add(course["授課教師"])

    return {
        "學期": courses_data["學期"],
        "標題": courses_data["標題"],
        "課程總數": courses_data["課程總數"],
        "類別數": courses_data["分類總數"],
        "授課教師數": len(teachers),
        "類別統計": category_stats
    }


if __name__ == "__main__":
    mcp.run()
