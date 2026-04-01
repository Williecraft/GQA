"""
中興大學全校行政人員統一查詢 API

整合 16 個處室的職員資料，提供跨處室查詢介面。
涵蓋：國際事務處、教務處、學務處、總務處、研究發展處、
      研發長辦公室、人事室、主計室、圖書館、體育室、
      校友中心、健康與諮商中心（院系專輔）、
      產學研鏈結中心、計算機及資訊網路中心、
      環境保護暨安全衛生中心、資訊工程學系
"""

import json
from pathlib import Path
from typing import Any
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("nchu_staff")

DATA_BASE = Path(__file__).parent.parent / "data" / "staff"

# ─── Registry ─────────────────────────────────────────────────────────────────
# data_files       : list of paths relative to DATA_BASE
# group_field      : field used for unit filtering (section / department / position)
# extra_search_fields : additional fields included in broad search (nchu_search_staff)
# data_type        : "staff" (default) or "counselor" (HAC special case)

STAFF_REGISTRY: dict[str, dict] = {
    "oia": {
        "name": "國際事務處",
        "short_desc": "國際交流、外籍生、陸生、簽證、居留、姊妹校、MOU、EMI課程、海外基地",
        "data_files": ["oia/oia_staff.json"],
        "group_field": "section",
        "extra_search_fields": ["website"],
        "website": "https://oia.nchu.edu.tw/",
    },
    "oaa": {
        "name": "教務處",
        "short_desc": "選課、學籍、成績、休學、退學、雙主修、輔系、招生、通識、雙語、EMI、教學發展",
        "data_files": ["oaa_staff_all.json"],
        "group_field": "department",
        "extra_search_fields": [],
        "website": "https://oaa.nchu.edu.tw/",
    },
    "osa": {
        "name": "學務處",
        "short_desc": "社團、宿舍、就業、職涯、校安、急難救助、就學貸款、原住民、生活輔導",
        "data_files": [
            "osa/osa_staff_dean.json",
            "osa/osa_staff_deputy.json",
            "osa/osa_staff_office.json",
            "osa/osa_staff_arm.json",
            "osa/osa_staff_laa.json",
            "osa/osa_staff_act.json",
            "osa/osa_staff_cdc.json",
            "osa/osa_staff_dorm.json",
            "osa/osa_staff_isrc.json",
        ],
        "group_field": "department",
        "extra_search_fields": [],
        "website": "https://www.osa.nchu.edu.tw/",
    },
    "oga": {
        "name": "總務處",
        "short_desc": "採購、停車管理、出納、薪資、營繕、工程、財產、場地、宿舍、駐警",
        "data_files": [
            "oga/oga_staff_home.json",
            "oga/oga_staff_business.json",
            "oga/oga_staff_procurement.json",
            "oga/oga_staff_cashier.json",
            "oga/oga_staff_construction.json",
            "oga/oga_staff_property.json",
            "oga/oga_staff_security.json",
        ],
        "group_field": "department",
        "extra_search_fields": [],
        "website": "https://oga.nchu.edu.tw/",
    },
    "rdoffice": {
        "name": "研究發展處",
        "short_desc": "學術獎勵、國科會計畫、產學合作、專利、技轉、貴重儀器、高教深耕、USR",
        "data_files": [
            "rdoffice/rdoffice_staff.json",
            "rdoffice/academic_dev_staff.json",
            "rdoffice/project_service_staff.json",
            "rdoffice/precision_instrument_staff.json",
            "rdoffice/hesp_staff.json",
        ],
        "group_field": "department",
        "extra_search_fields": [],
        "website": "https://research.nchu.edu.tw/",
    },
    "rd_director": {
        "name": "研發長辦公室",
        "short_desc": "研發長、副研發長、研發會議、高教深耕計畫、半導體學程、台積電、TSMC",
        "data_files": ["rdoffice/rd_director_staff.json"],
        "group_field": "department",
        "extra_search_fields": ["position"],
        "website": "https://research.nchu.edu.tw/",
    },
    "person": {
        "name": "人事室",
        "short_desc": "教師聘任、升等、考績、薪資、退休、保險、員額管理、訓練進修",
        "data_files": ["person/person_staff.json"],
        "group_field": "section",
        "extra_search_fields": [],
        "website": "https://person.nchu.edu.tw/",
    },
    "account": {
        "name": "主計室",
        "short_desc": "預算、決算、國科會計畫審核、校務基金、教育部補助、財務規劃",
        "data_files": ["account/account_staff.json"],
        "group_field": "section",
        "extra_search_fields": [],
        "website": "https://account.nchu.edu.tw/",
    },
    "library": {
        "name": "圖書館",
        "short_desc": "借還書、館際互借、資料庫、電子書、期刊採購、編目、學科館員、校史",
        "data_files": [
            "library/library_staff_dean.json",
            "library/library_staff_admin.json",
            "library/library_staff_catalog.json",
            "library/library_staff_circulation.json",
            "library/library_staff_reference.json",
            "library/library_staff_digital.json",
            "library/library_staff_it.json",
            "library/library_staff_history.json",
            "library/library_staff_press.json",
        ],
        "group_field": "department",
        "extra_search_fields": [],
        "website": "https://www.lib.nchu.edu.tw/",
    },
    "pe": {
        "name": "體育室",
        "short_desc": "體育課程、場地租借、游泳池、體育館、田徑場、代表隊、校運會",
        "data_files": ["pe/pe_staff.json"],
        "group_field": "section",
        "extra_search_fields": [],
        "website": "https://pe.nchu.edu.tw/",
    },
    "alumni": {
        "name": "校友中心",
        "short_desc": "校友證、停車證申請、捐款、校友活動、社群媒體、校友會聯絡",
        "data_files": ["alumni/alumni_staff.json"],
        "group_field": "section",
        "extra_search_fields": [],
        "website": "https://alumni.nchu.edu.tw/",
    },
    "hac": {
        "name": "健康與諮商中心（院系專輔）",
        "short_desc": "各院系諮商輔導、心理師、社工師、輔導轉銜、危機個案、班級輔導",
        "data_files": ["hac/hac_counselor_staff.json"],
        "group_field": "section",
        "data_type": "counselor",
        "extra_search_fields": ["college"],
        "website": "https://www.osa.nchu.edu.tw/osa/hac/",
    },
    "aicc": {
        "name": "產學研鏈結中心",
        "short_desc": "育成、創業、FITI、專利申請、技術移轉、授權、產學推動、GLORIA",
        "data_files": ["aicc/aicc_staff.json"],
        "group_field": "section",
        "extra_search_fields": ["office"],
        "website": "https://www.gcaic.nchu.edu.tw/",
    },
    "cinc": {
        "name": "計算機及資訊網路中心",
        "short_desc": "帳號、密碼、VPN、無線網路、校務系統、網路IP、資安、雲端、軟硬體採購",
        "data_files": ["cinc/cinc_staff.json"],
        "group_field": "section",
        "extra_search_fields": ["office_location"],
        "website": "https://cc.nchu.edu.tw/",
    },
    "oshepc": {
        "name": "環境保護暨安全衛生中心",
        "short_desc": "廢水、廢棄物、消防、職業安全衛生、化學品管理、溫室氣體、環境教育",
        "data_files": ["oshepc/oshepc_staff.json"],
        "group_field": "section",
        "extra_search_fields": ["certifications"],
        "website": "https://safety.nchu.edu.tw/",
    },
    "cs": {
        "name": "資訊工程學系",
        "short_desc": "選課、學籍、碩博士招生、電腦教室、場地、系辦行政",
        "data_files": ["cs/cs_staff.json"],
        "group_field": "position",
        "extra_search_fields": [],
        "website": "https://www.cs.nchu.edu.tw/",
    },
}


# ─── Data Loading ─────────────────────────────────────────────────────────────

def _normalize_responsibilities(value: Any) -> str:
    """Convert responsibilities list or string to plain string."""
    if isinstance(value, list):
        return "\n".join(value)
    return value or ""


def _load_counselor_data(raw: list) -> list:
    """
    Transform HAC counselor entries (college/department → counselor mapping)
    into standard staff-like records grouped by counselor name.
    Each counselor's 'responsibilities' lists all assigned departments.
    """
    counselors: dict[str, dict] = {}
    for item in raw:
        name = item.get("counselor_name", "")
        if not name:
            continue
        if name not in counselors:
            counselors[name] = {
                "name": name,
                "department": "健康與諮商中心",
                "section": "院系專輔",
                "phone": item.get("phone", ""),
                "extension": item.get("extension", ""),
                "email": "",
                "office_location": item.get("office_location", ""),
                "responsibilities": [],
                "college": "",
            }
        dept_entry = f"{item.get('college', '')} {item.get('department', '')}".strip()
        counselors[name]["responsibilities"].append(dept_entry)
        college = item.get("college", "")
        if college and college not in counselors[name]["college"]:
            counselors[name]["college"] = (
                counselors[name]["college"] + " " + college
            ).strip()
    for c in counselors.values():
        c["responsibilities"] = "；".join(c["responsibilities"])
    return list(counselors.values())


# Global data stores
_staff_db: dict[str, list] = {}   # office_id -> list of staff dicts
_meta_db: dict[str, dict] = {}    # office_id -> {last_updated, data_source, total_count}


def _load_all() -> None:
    for office_id, config in STAFF_REGISTRY.items():
        staff_list: list[dict] = []
        meta: dict = {"last_updated": "", "data_source": "", "total_count": 0}
        is_counselor = config.get("data_type") == "counselor"

        for rel_path in config["data_files"]:
            fpath = DATA_BASE / rel_path
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                raw = data.get("data", [])
                if is_counselor:
                    raw = _load_counselor_data(raw)
                file_meta = data.get("metadata", {})
                # Inject file-level location into each record if not already present
                file_location = file_meta.get("location", "")
                if file_location:
                    for staff in raw:
                        if not staff.get("location"):
                            staff["location"] = file_location
                staff_list.extend(raw)
                if not meta["last_updated"]:
                    meta["last_updated"] = file_meta.get("last_updated", "")
                if not meta["data_source"]:
                    meta["data_source"] = file_meta.get("data_source", "")
            except FileNotFoundError:
                pass
            except Exception as e:
                print(f"[WARN] 載入 {office_id}/{rel_path} 時發生錯誤: {e}")

        meta["total_count"] = len(staff_list)
        _staff_db[office_id] = staff_list
        _meta_db[office_id] = meta


_load_all()


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _format_staff(staff: dict, office_id: str, truncate: bool = True) -> dict:
    """Return a standardized output dict for one staff record."""
    resp = _normalize_responsibilities(staff.get("responsibilities", ""))
    if truncate and len(resp) > 200:
        resp = resp[:200] + "..."

    result: dict[str, Any] = {
        "name": staff.get("name", ""),
        "office": STAFF_REGISTRY[office_id]["name"],
        "office_id": office_id,
        "department": staff.get("department", ""),
        "section": staff.get("section", ""),
        "position": staff.get("position", ""),
        "phone": staff.get("phone", ""),
        "email": staff.get("email", ""),
        "responsibilities": resp,
    }
    # Include optional fields only when non-empty
    for opt in ("fax", "website", "deputy", "location", "office_location",
                "extension", "is_acting", "certifications"):
        val = staff.get(opt)
        if val:
            result[opt] = val
    return result


def _get_searchable_text(staff: dict, extra_fields: list) -> str:
    """Build a lowercase full-text search string from a staff record."""
    parts = [
        staff.get("name", ""),
        staff.get("department", ""),
        staff.get("section", ""),
        staff.get("position", ""),
        _normalize_responsibilities(staff.get("responsibilities", "")),
    ]
    for field in extra_fields:
        parts.append(str(staff.get(field, "")))
    return " ".join(parts).lower()


def _keyword_match(text: str, terms: list) -> bool:
    """Return True if ALL terms appear in text (AND logic)."""
    return all(t in text for t in terms)


# ─── MCP Tools ────────────────────────────────────────────────────────────────

@mcp.tool()
def nchu_find_staff(keywords: str, office: str = "", unit: str = "") -> str:
    """
    查詢中興大學行政人員（依業務關鍵字搜尋職掌）

    在職員的「職責描述」中精確搜尋關鍵字（AND 邏輯）。
    適合已知業務類型、想找到對應承辦人時使用。

    【可查詢的處室（office 參數值）】
    - oia：國際事務處（外籍生、簽證、姊妹校、EMI、海外基地）
    - oaa：教務處（選課、學籍、招生、通識、雙語）
    - osa：學務處（社團、宿舍、就業、校安、原住民）
    - oga：總務處（採購、停車、出納、營繕、財產、駐警）
    - rdoffice：研究發展處（計畫、產學合作、貴重儀器、高教深耕）
    - rd_director：研發長辦公室（研發長、副研發長、半導體學程）
    - person：人事室（聘任、考績、薪資、退休）
    - account：主計室（預算、決算、國科會審核、校務基金）
    - library：圖書館（借還書、資料庫、採購、館際互借）
    - pe：體育室（場地租借、課程、代表隊、游泳池）
    - alumni：校友中心（校友證、捐款、活動、校友會）
    - hac：健康與諮商中心—院系專輔（心理師、社工師）
    - aicc：產學研鏈結中心（育成、創業、專利、技轉）
    - cinc：計算機及資訊網路中心（帳號、網路、校務系統、資安）
    - oshepc：環境保護暨安全衛生中心（廢水、消防、化學品）
    - cs：資訊工程學系（選課、學籍、電腦教室）

    Args:
        keywords: 搜尋關鍵字，空格分隔多個關鍵字（AND 邏輯），如「停車證 申請」
        office: 限定處室 ID（選填），如「oga」「osa」，留空則搜尋全校
        unit: 限定單位/組別（選填），如「採購組」「外籍與大陸學生事務組」

    Returns:
        JSON string with matched staff, including office name and contact info

    Examples:
        >>> nchu_find_staff("停車證")                # 全校搜尋停車證業務
        >>> nchu_find_staff("採購", "oga")           # 只找總務處採購相關
        >>> nchu_find_staff("選課", unit="課務組")   # 限定單位
    """
    try:
        search_terms = [t.lower() for t in keywords.split() if t]
        if not search_terms:
            return json.dumps(
                {"error": "請提供搜尋關鍵字", "results": [], "total": 0},
                ensure_ascii=False, indent=2
            )

        target_offices = (
            [office] if office and office in STAFF_REGISTRY
            else list(STAFF_REGISTRY.keys())
        )

        results = []
        for oid in target_offices:
            group_field = STAFF_REGISTRY[oid]["group_field"]
            for staff in _staff_db.get(oid, []):
                # Unit filter
                if unit and unit not in staff.get(group_field, ""):
                    continue
                # Responsibilities-only search
                resp_text = _normalize_responsibilities(
                    staff.get("responsibilities", "")
                ).lower()
                if _keyword_match(resp_text, search_terms):
                    results.append(_format_staff(staff, oid))

        response = {
            "results": results,
            "total": len(results),
            "keywords": keywords,
            "office_filter": office if office else None,
            "unit_filter": unit if unit else None,
        }
        return json.dumps(response, ensure_ascii=False, indent=2)

    except Exception as e:
        return json.dumps(
            {"error": f"搜尋職員時發生錯誤: {str(e)}", "results": [], "total": 0},
            ensure_ascii=False, indent=2
        )


@mcp.tool()
def nchu_search_staff(keywords: str, office: str = "", limit: int = 5) -> str:
    """
    全文搜尋中興大學行政人員（姓名、單位、業務）

    搜尋範圍比 nchu_find_staff 更廣：涵蓋姓名、部門、組別、職稱及職責描述。
    適合不確定業務屬於哪個處室、或想用人名查詢時使用。

    與 nchu_find_staff 的差異：
    - nchu_find_staff：只搜尋職責描述，更精確，回傳全部符合結果
    - nchu_search_staff：全欄位搜尋，範圍更廣，有 limit 控制數量

    Args:
        keywords: 搜尋關鍵字，空格分隔多個關鍵字（AND 邏輯）
        office: 限定處室 ID（選填），留空則搜尋全校
        limit: 最多回傳幾筆，預設 10

    Returns:
        JSON string with matched staff, has_more flag, and total count

    Examples:
        >>> nchu_search_staff("王小明")              # 用姓名查詢
        >>> nchu_search_staff("資安", "cinc")        # 限定計資中心
        >>> nchu_search_staff("停車 管理", limit=5)
    """
    try:
        search_terms = [t.lower() for t in keywords.split() if t]
        if not search_terms:
            return json.dumps(
                {"error": "請提供搜尋關鍵字", "results": [], "total": 0},
                ensure_ascii=False, indent=2
            )

        target_offices = (
            [office] if office and office in STAFF_REGISTRY
            else list(STAFF_REGISTRY.keys())
        )

        results = []
        for oid in target_offices:
            extra = STAFF_REGISTRY[oid].get("extra_search_fields", [])
            for staff in _staff_db.get(oid, []):
                text = _get_searchable_text(staff, extra)
                if _keyword_match(text, search_terms):
                    results.append(_format_staff(staff, oid))

        total = len(results)
        has_more = total > limit
        results = results[:limit]

        response = {
            "results": results,
            "total": total,
            "showing": len(results),
            "has_more": has_more,
            "keywords": keywords,
            "office_filter": office if office else None,
            "limit": limit,
        }
        return json.dumps(response, ensure_ascii=False, indent=2)

    except Exception as e:
        return json.dumps(
            {"error": f"搜尋職員時發生錯誤: {str(e)}", "results": [], "total": 0},
            ensure_ascii=False, indent=2
        )


@mcp.tool()
def nchu_list_offices() -> str:
    """
    列出所有可查詢的處室及人員統計

    顯示所有處室的 ID、名稱、業務描述與人員數量。
    查詢到 office_id 後，可傳入 nchu_find_staff 或 nchu_search_staff 的 office 參數。

    Returns:
        JSON string with office list, staff counts, and total
    """
    try:
        offices = []
        for oid, config in STAFF_REGISTRY.items():
            meta = _meta_db.get(oid, {})
            offices.append({
                "office_id": oid,
                "name": config["name"],
                "description": config["short_desc"],
                "staff_count": meta.get("total_count", 0),
                "website": config.get("website", ""),
                "last_updated": meta.get("last_updated", ""),
            })

        total_staff = sum(o["staff_count"] for o in offices)
        response = {
            "offices": offices,
            "total_offices": len(offices),
            "total_staff": total_staff,
            "usage": "使用 nchu_find_staff(keywords, office='office_id') 搜尋特定處室",
        }
        return json.dumps(response, ensure_ascii=False, indent=2)

    except Exception as e:
        return json.dumps(
            {"error": f"獲取處室列表時發生錯誤: {str(e)}", "offices": []},
            ensure_ascii=False, indent=2
        )


if __name__ == "__main__":
    mcp.run(transport="stdio")
