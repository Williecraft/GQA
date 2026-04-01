#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
從課程資料中提取教師資訊

從現有的課程資料（data/courses/all_courses_syllabi/）中提取教師資訊，
作為系所網頁爬蟲的補充資料來源。

提取的資訊包括：
- 教師姓名
- 開課系所
- 授課科目
- 學期資訊
"""

import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any

# 將 project root 加入 path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# 路徑設定
COURSES_DIR = PROJECT_ROOT / "data" / "courses" / "all_courses_syllabi"
OUTPUT_FILE = PROJECT_ROOT / "data" / "teachers" / "teachers_from_courses.json"


def semester_to_description(semester: str) -> str:
    """將學期代碼轉換為人類可讀格式

    Args:
        semester: 學期代碼，如 "1142"

    Returns:
        人類可讀格式，如 "113學年度第2學期"
    """
    if not semester or len(semester) != 4:
        return semester

    year = semester[:3]
    term = semester[3]
    term_str = "第1學期" if term == "1" else "第2學期"
    return f"{year}學年度{term_str}"


def extract_teachers_from_semester(semester_file: Path) -> Dict[str, Dict[str, Any]]:
    """從單一學期課程資料中提取教師資訊

    Args:
        semester_file: 學期課程資料檔案路徑

    Returns:
        Dict: 以教師姓名為 key 的教師資料字典
    """
    teachers: Dict[str, Dict[str, Any]] = {}

    try:
        with open(semester_file, "r", encoding="utf-8") as f:
            courses = json.load(f)
    except Exception as e:
        print(f"讀取檔案失敗 {semester_file}: {e}")
        return teachers

    # 取得學期代碼
    semester = semester_file.stem.replace("courses_", "")

    for course in courses:
        teacher_name = course.get("上課教師", "").strip()

        # 跳過空白或無效的教師名稱
        if not teacher_name or teacher_name in ["", "未定", "待聘"]:
            continue

        # 處理多位教師的情況（用頓號或逗號分隔）
        teacher_names = []
        for sep in ["、", ",", "/"]:
            if sep in teacher_name:
                teacher_names = [t.strip() for t in teacher_name.split(sep)]
                break

        if not teacher_names:
            teacher_names = [teacher_name]

        # 處理每位教師
        for name in teacher_names:
            if not name or len(name) > 20:
                continue

            if name not in teachers:
                teachers[name] = {
                    "name": name,
                    "departments": set(),
                    "courses": [],
                    "semesters": set(),
                    "course_count": 0,
                }

            # 更新教師資料
            dept = course.get("開課單位", "")
            if dept:
                teachers[name]["departments"].add(dept)

            teachers[name]["semesters"].add(semester)
            teachers[name]["course_count"] += 1

            # 記錄授課科目（只記錄最近的）
            if len(teachers[name]["courses"]) < 20:
                course_info = {
                    "course_name": course.get("科目名稱", ""),
                    "department": dept,
                    "semester": semester,
                    "semester_desc": semester_to_description(semester),
                }
                teachers[name]["courses"].append(course_info)

    return teachers


def merge_teacher_data(
    all_teachers: Dict[str, Dict[str, Any]],
    new_teachers: Dict[str, Dict[str, Any]]
) -> Dict[str, Dict[str, Any]]:
    """合併教師資料

    Args:
        all_teachers: 現有教師資料
        new_teachers: 新提取的教師資料

    Returns:
        Dict: 合併後的教師資料
    """
    for name, data in new_teachers.items():
        if name in all_teachers:
            # 合併資料
            all_teachers[name]["departments"].update(data["departments"])
            all_teachers[name]["semesters"].update(data["semesters"])
            all_teachers[name]["course_count"] += data["course_count"]

            # 合併課程（限制數量）
            existing_courses = {
                (c["course_name"], c["semester"])
                for c in all_teachers[name]["courses"]
            }
            for course in data["courses"]:
                key = (course["course_name"], course["semester"])
                if key not in existing_courses and len(all_teachers[name]["courses"]) < 50:
                    all_teachers[name]["courses"].append(course)
        else:
            all_teachers[name] = data

    return all_teachers


def finalize_teacher_data(teachers: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """最終處理教師資料

    - 將 set 轉換為 list
    - 排序
    - 計算統計資訊

    Args:
        teachers: 教師資料字典

    Returns:
        List[Dict]: 處理後的教師資料列表
    """
    result = []

    for name, data in teachers.items():
        # 轉換 set 為 list
        departments = sorted(list(data["departments"]))
        semesters = sorted(list(data["semesters"]), reverse=True)

        # 決定主要系所（出現最多的）
        dept_counts = defaultdict(int)
        for course in data["courses"]:
            dept = course.get("department", "")
            if dept:
                dept_counts[dept] += 1

        primary_department = ""
        if dept_counts:
            primary_department = max(dept_counts.keys(), key=lambda x: dept_counts[x])

        # 按學期排序課程（最新的在前）
        courses = sorted(data["courses"], key=lambda x: x["semester"], reverse=True)

        teacher_record = {
            "id": f"teacher_course_{hash(name) % 1000000:06d}",
            "name": name,
            "name_en": "",
            "title": "",  # 課程資料中沒有職稱
            "department": primary_department,
            "departments": departments,
            "college": "",  # 需要後續處理
            "research_areas": [],
            "email": "",
            "phone": "",
            "semesters": semesters,
            "semesters_count": len(semesters),
            "course_count": data["course_count"],
            "courses": courses[:20],  # 只保留最近 20 門課
            "source": "course_data",
        }

        result.append(teacher_record)

    # 按課程數量排序
    result.sort(key=lambda x: x["course_count"], reverse=True)

    return result


def extract_all_teachers(
    limit_semesters: int = 0,
    output_file: Path = OUTPUT_FILE,
) -> Dict[str, Any]:
    """從所有課程資料中提取教師資訊

    Args:
        limit_semesters: 只處理最近 N 個學期，0 表示全部
        output_file: 輸出檔案路徑

    Returns:
        Dict: 處理結果摘要
    """
    print("=" * 60)
    print("從課程資料提取教師資訊")
    print("=" * 60)
    print(f"開始時間: {datetime.now().isoformat()}")
    print()

    # 取得所有課程檔案
    course_files = sorted(COURSES_DIR.glob("courses_*.json"), reverse=True)

    if limit_semesters > 0:
        course_files = course_files[:limit_semesters]

    print(f"找到 {len(course_files)} 個學期資料")

    # 提取教師資料
    all_teachers: Dict[str, Dict[str, Any]] = {}

    for course_file in course_files:
        semester = course_file.stem.replace("courses_", "")
        print(f"  處理: {semester_to_description(semester)}")

        semester_teachers = extract_teachers_from_semester(course_file)
        all_teachers = merge_teacher_data(all_teachers, semester_teachers)

    # 最終處理
    final_teachers = finalize_teacher_data(all_teachers)

    print()
    print(f"提取完成: 共 {len(final_teachers)} 位教師")

    # 統計資訊
    total_courses = sum(t["course_count"] for t in final_teachers)
    departments = set()
    for t in final_teachers:
        departments.update(t["departments"])

    print(f"涵蓋系所: {len(departments)} 個")
    print(f"課程總數: {total_courses}")

    # 儲存結果
    output_data = {
        "metadata": {
            "extracted_at": datetime.now().isoformat(),
            "semesters_processed": len(course_files),
            "total_teachers": len(final_teachers),
            "total_courses": total_courses,
            "total_departments": len(departments),
            "source": "course_data",
        },
        "teachers": final_teachers,
    }

    # 確保輸出目錄存在
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    print(f"\n已儲存至: {output_file}")
    print(f"結束時間: {datetime.now().isoformat()}")

    return {
        "success": True,
        "output_path": str(output_file),
        "total_teachers": len(final_teachers),
        "total_courses": total_courses,
        "semesters_processed": len(course_files),
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="從課程資料提取教師資訊")
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="只處理最近 N 個學期（預設：全部）",
    )
    parser.add_argument(
        "--output",
        type=str,
        help="輸出檔案路徑",
    )

    args = parser.parse_args()

    output = Path(args.output) if args.output else OUTPUT_FILE

    result = extract_all_teachers(
        limit_semesters=args.limit,
        output_file=output,
    )

    if not result.get("success", False):
        print(f"\n錯誤: {result.get('error', '未知錯誤')}")
        sys.exit(1)
