"""FastMCP tool that provides NCHU library space booking functionality.

This tool provides APIs for booking library spaces and study rooms at NCHU.
When users ask about booking spaces or study rooms, you should also provide
the web interface URL: https://space.lib.nchu.edu.tw/pwaspace/
"""

import os
import json
import base64
import fcntl
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from mcp.server.fastmcp import FastMCP
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

mcp = FastMCP("nchu_library_space_booking")

# 從環境變數讀取認證資訊
SPACE_BOOKING_ACCOUNT = os.getenv("SPACE_BOOKING_ACCOUNT", "")
SPACE_BOOKING_PASSWORD = os.getenv("SPACE_BOOKING_PASSWORD", "")
SPACE_BOOKING_AES_KEY = os.getenv("SPACE_BOOKING_AES_KEY", "NCHULIBAIBOOK123")
SPACE_BOOKING_AES_IV = os.getenv("SPACE_BOOKING_AES_IV", "ELTLIBAIBOOK1234")

BASE_URL = "https://space.lib.nchu.edu.tw"

# 快取目錄設定
CACHE_DIR = Path(".cache/space_booking")
SYSTEM_CACHE_FILE = CACHE_DIR / "system_auth.json"
READER_CACHE_DIR = CACHE_DIR / "readers"


def _ensure_cache_dir():
    """確保快取目錄存在"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    READER_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _read_json_with_lock(file_path: Path) -> Optional[Dict]:
    """帶檔案鎖的 JSON 讀取（跨 process 安全）"""
    if not file_path.exists():
        return None

    try:
        with open(file_path, 'r') as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_SH)  # 共享鎖（讀）
            try:
                data = json.load(f)
                return data
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except (json.JSONDecodeError, IOError):
        return None


def _write_json_with_lock(file_path: Path, data: Dict):
    """帶檔案鎖的 JSON 寫入（跨 process 安全）"""
    _ensure_cache_dir()
    with open(file_path, 'w') as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)  # 獨佔鎖（寫）
        try:
            json.dump(data, f, indent=2)
        finally:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)


def _get_system_auth_from_file() -> Optional[Dict]:
    """從檔案讀取系統認證快取"""
    data = _read_json_with_lock(SYSTEM_CACHE_FILE)
    if data and not _is_expired(data.get("expire", "")):
        return data
    return None


def _save_system_auth_to_file(sid: str, expire: str):
    """保存系統認證到檔案"""
    _write_json_with_lock(SYSTEM_CACHE_FILE, {
        "sid": sid,
        "expire": expire
    })


def _get_reader_auth_from_file(reader_id: str) -> Optional[Dict]:
    """從檔案讀取讀者認證快取"""
    file_path = READER_CACHE_DIR / f"{reader_id}.json"
    data = _read_json_with_lock(file_path)
    if data and not _is_expired(data.get("expire", "")):
        return data
    return None


def _save_reader_auth_to_file(reader_id: str, reader_info: Dict):
    """保存讀者認證到檔案"""
    file_path = READER_CACHE_DIR / f"{reader_id}.json"
    _write_json_with_lock(file_path, reader_info)


def _clear_reader_cache(reader_id: str):
    """清除特定讀者的認證快取檔案"""
    file_path = READER_CACHE_DIR / f"{reader_id}.json"
    if file_path.exists():
        file_path.unlink()


def _clear_system_cache():
    """清除系統認證快取檔案"""
    if SYSTEM_CACHE_FILE.exists():
        SYSTEM_CACHE_FILE.unlink()


def _clear_all_reader_caches():
    """清除所有讀者認證快取檔案（當 sid 失效時使用）"""
    if READER_CACHE_DIR.exists():
        for cache_file in READER_CACHE_DIR.glob("*.json"):
            cache_file.unlink()


def _retry_on_auth_invalid(func):
    """裝飾器：當認證失效時自動清除快取並重試

    處理以下情況：
    - rescode='3': authid 無效 → 清除該讀者快取
    - rescode='4': sid 無效 → 清除 sid 和所有讀者快取
    - rescode='5': sid 過期 → 清除 sid 和所有讀者快取
    """
    from functools import wraps

    @wraps(func)
    def wrapper(*args, **kwargs):
        # 第一次執行
        result = func(*args, **kwargs)

        rescode = result.get('rescode')

        # 檢查是否為認證失效
        if rescode == '3':
            # authid 無效：清除該讀者的快取
            if args:
                reader_id = args[0]
            elif 'reader_id' in kwargs:
                reader_id = kwargs['reader_id']
            else:
                return result

            _clear_reader_cache(reader_id)
            result = func(*args, **kwargs)

        elif rescode in ['4', '5']:
            # sid 無效或過期：清除 system cache 和所有 reader cache
            _clear_system_cache()
            _clear_all_reader_caches()
            result = func(*args, **kwargs)

        return result

    return wrapper


def aes_encrypt(plaintext: str) -> str:
    """使用 AES 128-bit CBC 模式加密字串

    Args:
        plaintext: 要加密的明文字串

    Returns:
        Base64 編碼的加密字串
    """
    key = SPACE_BOOKING_AES_KEY.encode('utf-8')
    iv = SPACE_BOOKING_AES_IV.encode('utf-8')

    cipher = AES.new(key, AES.MODE_CBC, iv)
    padded_data = pad(plaintext.encode('utf-8'), AES.block_size)
    encrypted = cipher.encrypt(padded_data)

    return base64.b64encode(encrypted).decode('utf-8')


def _parse_datetime(date_str: str) -> datetime:
    """解析 API 回傳的日期時間字串

    Args:
        date_str: 格式為 "yyyy/MM/dd HH:mm:ss" 的日期字串

    Returns:
        datetime 物件
    """
    return datetime.strptime(date_str, "%Y/%m/%d %H:%M:%S")


def _is_expired(expire_str: str) -> bool:
    """檢查認證是否已過期

    Args:
        expire_str: 過期時間字串

    Returns:
        True 表示已過期，False 表示仍有效
    """
    try:
        expire_time = _parse_datetime(expire_str)
        # 提前 5 分鐘刷新，避免邊界情況
        return datetime.now() >= (expire_time - timedelta(minutes=5))
    except:
        return True


def _validate_booking_date(date_str: str, reader_id: str = "") -> Tuple[bool, str]:
    """驗證預約日期是否在允許範圍內（兩週內）且非假日

    Args:
        date_str: 日期字串，格式為 "yyyy/MM/dd" 或 "yyyyMMdd"
        reader_id: 讀者證號/學號（用於查詢假日資訊，為空則略過假日驗證）

    Returns:
        (is_valid, error_message):
            - is_valid: True 表示日期有效，False 表示無效
            - error_message: 錯誤訊息（日期有效時為空字串）
    """
    try:
        # 處理兩種日期格式
        if '/' in date_str:
            date_obj = datetime.strptime(date_str, "%Y/%m/%d")
        else:
            date_obj = datetime.strptime(date_str, "%Y%m%d")

        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        max_date = today + timedelta(days=13)

        # 檢查日期是否在今天到兩週後的範圍內
        if date_obj.date() < today.date():
            return False, f"預約日期 {date_str} 不可早於今天"
        elif date_obj.date() > max_date.date():
            return False, f"預約日期 {date_str} 超過兩週限制（最晚可預約至 {max_date.strftime('%Y/%m/%d')}）"

        # 驗證是否為假日（需要 reader_id）
        if reader_id:
            holiday_result = space_get_holidays(reader_id)
            if holiday_result.get("rescode") == "1":
                holiday_set = {h["holiday_CE"] for h in holiday_result.get("holidays", [])}
                date_key = date_obj.strftime("%Y%m%d")
                if date_key in holiday_set:
                    # 找出假日名稱
                    holiday_name = next(
                        (h["holidayname"] for h in holiday_result["holidays"] if h["holiday"] == date_key),
                        "假日"
                    )
                    return False, f"預約日期 {date_str} 為假日（{holiday_name}），無法預約"

        return True, ""
    except ValueError:
        return False, f"日期格式錯誤: {date_str}"


# 空間類型最少人數要求配置（使用 spacetype 代碼）
# spacetype 對應：2=讀者討論室, 3=多媒體聆賞席, 4=小團體視聽室, 6=興閱坊討論室, 7=多媒體創作坊, 8=自習室, 9=興閱坊愛學區
SPACE_MIN_USERS = {
    '2': 3,  # 讀者討論室
    '4': 3,  # 小團體視聽室
    '6': 3   # 興閱坊討論室
}

# spacetype 名稱對應表（用於錯誤訊息）
SPACETYPE_NAMES = {
    '2': '讀者討論室',
    '3': '多媒體聆賞席',
    '4': '小團體視聽室',
    '6': '興閱坊討論室',
    '7': '多媒體創作坊',
    '8': '自習室',
    '9': '興閱坊愛學區'
}


def _validate_min_users(spacetype: str, user_ids: Optional[str]) -> Tuple[bool, str]:
    """驗證預約人數是否符合空間類型的最少人數要求

    Args:
        spacetype: 空間類型代碼（字串格式，如 '2', '4', '6'）
        user_ids: 使用者編號，多筆以逗號分隔

    Returns:
        (is_valid, error_message):
            - is_valid: True 表示人數有效，False 表示人數不足
            - error_message: 錯誤訊息（人數有效時為空字串）
    """
    # 檢查此空間類型是否有最少人數要求
    if spacetype not in SPACE_MIN_USERS:
        return True, ""

    min_users = SPACE_MIN_USERS[spacetype]
    spacetype_name = SPACETYPE_NAMES.get(spacetype, f"空間類型{spacetype}")

    # 計算實際預約人數
    if not user_ids or not user_ids.strip():
        actual_users = 0
    else:
        # 以逗號分隔並過濾空字串
        user_list = [uid.strip() for uid in user_ids.split(',') if uid.strip()]
        actual_users = len(user_list)

    # 驗證人數
    if actual_users < min_users:
        return False, f"{spacetype_name}需要至少 {min_users} 人才能預約，目前只有 {actual_users} 人"

    return True, ""


def _get_system_auth() -> Tuple[bool, str, Optional[str]]:
    """取得或刷新系統認證碼 (sid)

    使用檔案快取，支援跨 process 共享

    Returns:
        (success, sid_or_error_msg, error_code):
            - success: 是否成功
            - sid_or_error_msg: 成功時為 sid，失敗時為錯誤訊息
            - error_code: 錯誤代碼 (成功時為 None)
    """
    # 從檔案讀取快取
    cache = _get_system_auth_from_file()
    if cache:
        return True, cache["sid"], None

    # 重新取得系統認證
    if not SPACE_BOOKING_ACCOUNT or not SPACE_BOOKING_PASSWORD:
        return False, "環境變數 SPACE_BOOKING_ACCOUNT 或 SPACE_BOOKING_PASSWORD 未設定", "2"

    url = f"{BASE_URL}/API_User/appauth.aspx"
    data = {
        "account": SPACE_BOOKING_ACCOUNT,
        "password": SPACE_BOOKING_PASSWORD
    }

    try:
        response = requests.post(url, data=data)
        response.raise_for_status()
        result = response.json()[0]

        if result.get("rescode") == "1" and result.get("resdata"):
            resdata = result["resdata"][0]
            sid = resdata.get("sid")
            expire = resdata.get("expire")

            # 保存到檔案快取
            _save_system_auth_to_file(sid, expire)

            return True, sid, None
        else:
            return False, result.get("resmsg", "認證失敗"), result.get("rescode")

    except Exception as e:
        return False, f"請求失敗: {str(e)}", "0"


def _get_reader_auth(reader_id: str, lang: str = "zh-tw") -> Tuple[bool, str, Optional[str], Optional[Dict]]:
    """取得或刷新讀者認證 (authid)

    使用檔案快取，支援跨 process 共享

    Args:
        reader_id: 讀者證號/學號
        lang: 語系

    Returns:
        (success, authid_or_error_msg, error_code, reader_info):
            - success: 是否成功
            - authid_or_error_msg: 成功時為 authid，失敗時為錯誤訊息
            - error_code: 錯誤代碼 (成功時為 None)
            - reader_info: 讀者資訊 (包含 isblacklist 等)
    """
    # 從檔案讀取快取
    cache = _get_reader_auth_from_file(reader_id)
    if cache:
        return True, cache["authid"], None, cache

    # 先確保有有效的系統認證
    success, sid, error_code = _get_system_auth()
    if not success:
        return False, sid, error_code, None

    # 取得讀者認證
    url = f"{BASE_URL}/API_User/readerauth.aspx"
    params = f"sid={sid}&readerid={reader_id}&clientid=LIBAI&lang={lang}"
    encrypted_param = aes_encrypt(params)
    data = {"param": encrypted_param}

    try:
        response = requests.post(url, data=data)
        response.raise_for_status()
        result = response.json()[0]

        if result.get("rescode") == "1" and result.get("resdata"):
            resdata = result["resdata"][0]
            reader_info = {
                "authid": resdata.get("authid"),
                "expire": resdata.get("expire"),
                "isblacklist": resdata.get("isblacklist")
            }

            # 保存到檔案快取
            _save_reader_auth_to_file(reader_id, reader_info)

            return True, reader_info["authid"], None, reader_info
        else:
            return False, result.get("resmsg", "認證失敗"), result.get("rescode"), None

    except Exception as e:
        return False, f"請求失敗: {str(e)}", "0", None


@mcp.tool()
@_retry_on_auth_invalid
def space_get_reader_space_types(reader_id: str) -> Dict:
    """取得讀者狀態與可預約的空間類型（預約流程起點）

    這個工具是空間預約流程的第一步，同時回傳：
    1. 讀者是否違規停權
    2. 讀者可預約的空間類型列表

    當使用者詢問空間預約相關問題時,建議同時提供自學空間系統的預約網址:
    https://space.lib.nchu.edu.tw/pwaspace/
    補充說明: 研究小間不是討論室，有的人會因為沒有權限看不到研究小間出現在回傳資料，請不要拿討論室的內容回他
    Args:
        reader_id: 讀者證號/學號

    Returns:
        Dict: 包含以下欄位:
            - rescode: 回應代碼
            - resmsg: 訊息
            - isblacklist: 是否違規停權 (0:否, 1:是)
            - space_types: 空間類型列表 (成功時)
                - spacetype: 空間類型代碼
                - spacetypename: 空間類型名稱
    """
    # 自動取得認證（同時取得 reader_info 以獲取停權狀態）
    success_sid, sid, error_code_sid = _get_system_auth()
    if not success_sid:
        return {"rescode": error_code_sid or "0", "resmsg": sid}

    success_auth, authid, error_code_auth, reader_info = _get_reader_auth(reader_id)
    if not success_auth:
        return {"rescode": error_code_auth or "0", "resmsg": authid}

    isblacklist = reader_info.get("isblacklist", "0") if reader_info else "0"

    url = f"{BASE_URL}/API_User/readerspacetype.aspx"
    data = {
        "sid": sid,
        "authid": authid
    }

    try:
        response = requests.post(url, data=data)
        response.raise_for_status()

        # 解析 XML 回應
        root = ET.fromstring(response.text)
        rescode = root.find('rescode').text if root.find('rescode') is not None else "0"
        resmsg = root.find('resmsg').text if root.find('resmsg') is not None else ""

        if rescode == "1":
            # 解析所有 resdata 元素
            space_types = []
            for resdata in root.findall('resdata'):
                spacetype_elem = resdata.find('spacetype')
                spacetypename_elem = resdata.find('spacetypename')

                space_types.append({
                    "spacetype": spacetype_elem.text if spacetype_elem is not None else "",
                    "spacetypename": spacetypename_elem.text if spacetypename_elem is not None else ""
                })

            return {
                "rescode": rescode,
                "resmsg": resmsg,
                "isblacklist": isblacklist,
                "space_types": space_types
            }
        else:
            return {
                "rescode": rescode,
                "resmsg": resmsg,
                "isblacklist": isblacklist
            }

    except Exception as e:
        return {
            "rescode": "0",
            "resmsg": "請求失敗",
            "error": str(e)
        }


@mcp.tool()
def space_verify_readers(reader_id: str, spacetype: str, other_user_ids: str) -> Dict:
    """確認其他使用者身份 (多人預約空間時使用)

    Args:
        reader_id: 主要讀者證號/學號 (用於認證)
        spacetype: 空間類型代碼
        other_user_ids: 其他使用者編號，多筆以逗號分隔 (例: "123,456,789")

    Returns:
        Dict: 包含以下欄位:
            - rescode: 回應代碼 (0:未知錯誤, 1:成功, 2:失敗, 4:sid無效, 5:sid過期, 6:資料庫錯誤, 99:其他訊息)
            - resmsg: 訊息
    """
    # 自動取得系統認證
    success_sid, sid, error_code_sid = _get_system_auth()
    if not success_sid:
        return {"rescode": error_code_sid or "0", "resmsg": sid}

    url = f"{BASE_URL}/API_User/readerverify.aspx"
    data = {
        "sid": sid,
        "spacetype": spacetype,
        "userid": other_user_ids
    }

    try:
        response = requests.post(url, data=data)
        response.raise_for_status()
        result = response.json()[0]

        return {
            "rescode": result.get("rescode"),
            "resmsg": result.get("resmsg")
        }

    except Exception as e:
        return {
            "rescode": "0",
            "resmsg": "請求失敗",
            "error": str(e)
        }


@mcp.tool()
@_retry_on_auth_invalid
def space_get_zones(reader_id: str, spacetype: str) -> Dict:
    """取得空間類型的區域列表

    Args:
        reader_id: 讀者證號/學號
        spacetype: 空間類型代碼

    Returns:
        Dict: 包含以下欄位:
            - rescode: 回應代碼
            - resmsg: 訊息
            - zones: 區域列表 (成功時)
                - zoneid: 區域代碼
                - zonename: 區域名稱

    Returns also:
        - image_paths: 各區域平面圖路徑對應表，key 為區域名稱，value 為圖片路徑列表
    """
    # 自動取得認證
    success_sid, sid, error_code_sid = _get_system_auth()
    if not success_sid:
        return {"rescode": error_code_sid or "0", "resmsg": sid}

    success_auth, authid, error_code_auth, _ = _get_reader_auth(reader_id)
    if not success_auth:
        return {"rescode": error_code_auth or "0", "resmsg": authid}

    url = f"{BASE_URL}/API_User/zonesch.aspx"
    data = {
        "sid": sid,
        "authid": authid,
        "spacetype": spacetype
    }

    try:
        response = requests.post(url, data=data)
        response.raise_for_status()

        # 解析 XML 回應
        root = ET.fromstring(response.text)
        rescode = root.find('rescode').text if root.find('rescode') is not None else "0"
        resmsg = root.find('resmsg').text if root.find('resmsg') is not None else ""

        if rescode == "1":
            # 解析所有 resdata 元素
            zones = []
            for resdata in root.findall('resdata'):
                zoneid_elem = resdata.find('zoneid')
                zonename_elem = resdata.find('zonename')

                zones.append({
                    "zoneid": zoneid_elem.text if zoneid_elem is not None else "",
                    "zonename": zonename_elem.text if zonename_elem is not None else ""
                })

            return {
                "rescode": rescode,
                "resmsg": resmsg,
                "zones": zones,
                "image_paths": space_get_image_paths()
            }
        else:
            return {
                "rescode": rescode,
                "resmsg": resmsg
            }

    except Exception as e:
        return {
            "rescode": "0",
            "resmsg": "請求失敗",
            "error": str(e)
        }


@mcp.tool()
@_retry_on_auth_invalid
def space_search_devices(
    reader_id: str,
    spacetype: str,
    sdate: str,
    zoneid: str,
    edate: Optional[str] = None,
    seqdays: Optional[int] = None,
    shh: Optional[str] = None,
    smm: Optional[str] = None,
    ehh: Optional[str] = None,
    emm: Optional[str] = None
) -> Dict:
    """查詢可預約的空間或座位

    研究小間模式需提供: zoneid, sdate, edate, seqdays
    時段制模式需提供: zoneid, sdate, shh, smm, ehh, emm
    使用前需先使用space_get_zones取得zoneid

    Args:
        reader_id: 讀者證號/學號
        spacetype: 空間類型代碼，來自 space_get_reader_space_types 回傳的 space_types[].spacetype
        sdate: 起始日期 (格式: yyyy/MM/dd, 例: 2013/05/01) - 限制在兩週內(今天+13天)
        zoneid: 區域代碼，來自 space_get_zones 回傳的 zones[].zoneid（必填，缺少會導致回傳空結果）
        edate: 結束日期 (研究小間必填, 格式: yyyy/MM/dd) - 限制在兩週內(今天+13天)
        seqdays: 連續可預約日數 (研究小間必填)
        shh: 開始時 (時段制必填, 兩碼格式, 例: 08)
        smm: 開始分 (時段制必填, 兩碼格式, 例: 00)
        ehh: 結束時 (時段制必填, 兩碼格式, 例: 17)
        emm: 結束分 (時段制必填, 兩碼格式, 例: 30)

    Returns:
        Dict: 包含以下欄位:
            - rescode: 回應代碼
            - resmsg: 訊息
            - devices: 空間/座位列表 (成功時)
                - maxcanbookdays: 連續可預約日數
                - deviceid: API 內部代碼，傳給 space_search_timeseg 和 space_add_booking 使用（非座位顯示名稱）
                - devicename: 座位顯示名稱（僅供使用者辨識，不可用於後續 API 呼叫）
                - deviceusetype: 使用類型 (1:一般, 2:現場保留, 3:設備, 4:無障礙, 5:預備)
                - deviceinfo: 設備資訊

    Note:
        所有預約日期限制在未來兩週內。
    """
    # 驗證起始日期
    is_valid, error_msg = _validate_booking_date(sdate, reader_id)
    if not is_valid:
        return {"rescode": "99", "resmsg": error_msg}

    # 驗證結束日期（如果有提供）
    if edate:
        is_valid, error_msg = _validate_booking_date(edate, reader_id)
        if not is_valid:
            return {"rescode": "99", "resmsg": error_msg}

    # 自動取得認證
    success_sid, sid, error_code_sid = _get_system_auth()
    if not success_sid:
        return {"rescode": error_code_sid or "0", "resmsg": sid}

    success_auth, authid, error_code_auth, _ = _get_reader_auth(reader_id)
    if not success_auth:
        return {"rescode": error_code_auth or "0", "resmsg": authid}

    url = f"{BASE_URL}/API_User/devicesch.aspx"
    data = {
        "sid": sid,
        "authid": authid,
        "spacetype": spacetype,
        "sdate": sdate,
        "zoneid": zoneid
    }
    if edate:
        data["edate"] = edate
    if seqdays is not None:
        data["seqdays"] = str(seqdays)
    if shh:
        data["shh"] = shh
    if smm:
        data["smm"] = smm
    if ehh:
        data["ehh"] = ehh
    if emm:
        data["emm"] = emm

    try:
        response = requests.post(url, data=data)
        response.raise_for_status()

        # 解析 XML 回應
        root = ET.fromstring(response.text)
        rescode = root.find('rescode').text if root.find('rescode') is not None else "0"
        resmsg = root.find('resmsg').text if root.find('resmsg') is not None else ""

        if rescode == "1":
            # 解析所有 resdata 元素
            devices = []
            for resdata in root.findall('resdata'):
                maxcanbookdays_elem = resdata.find('maxcanbookdays')
                deviceid_elem = resdata.find('deviceid')
                devicename_elem = resdata.find('devicename')
                deviceusetype_elem = resdata.find('deviceusetype')
                deviceinfo_elem = resdata.find('deviceinfo')

                devices.append({
                    "maxcanbookdays": maxcanbookdays_elem.text if maxcanbookdays_elem is not None else "",
                    "deviceid": deviceid_elem.text if deviceid_elem is not None else "",
                    "devicename": devicename_elem.text if devicename_elem is not None else "",
                    "deviceusetype": deviceusetype_elem.text if deviceusetype_elem is not None else "",
                    "deviceinfo": deviceinfo_elem.text if deviceinfo_elem is not None else ""
                })

            return {
                "rescode": rescode,
                "resmsg": resmsg,
                "devices": devices
            }
        else:
            return {
                "rescode": rescode,
                "resmsg": resmsg
            }

    except Exception as e:
        return {
            "rescode": "0",
            "resmsg": "請求失敗",
            "error": str(e)
        }


@mcp.tool()
@_retry_on_auth_invalid
def space_search_timeseg(
    reader_id: str,
    spacetype: str,
    deviceid: str,
    sdate: str,
    edate: Optional[str] = None
) -> Dict:
    """查詢可預約的空間/座位時段

    Args:
        reader_id: 讀者證號/學號
        spacetype: 空間類型代碼，來自 space_get_reader_space_types 回傳的 space_types[].spacetype
        deviceid: 來自 space_search_devices 回傳的 devices[].deviceid（API 內部代碼，非座位顯示名稱）
        sdate: 起始日期 (格式: yyyy/MM/dd) - 限制在兩週內(+13天)
        edate: 結束日期 (研究小間必填, 格式: yyyy/MM/dd) - 限制在兩週內(+13天)

    Returns:
        Dict: 包含以下欄位:
            - rescode: 回應代碼
            - resmsg: 訊息
            - timeseg: 時段列表 (成功時)
                - devicename: 空間座位名稱
                - oncecanbooktime: 一次可預約天數/時數
                - bookdate: 預約日期（僅供顯示，不可傳給 space_add_booking）
                - booktime: 預約時間（僅供顯示，不可傳給 space_add_booking）
                - bookvalue: 預約值，傳給 space_add_booking 的 booktime 參數時使用此欄位
                - canbook: 是否可預約 (0:不可, 1:可)
                - closeday: 是否閉館日 (0:否, 1:是)
                - reason: 閉館日原因

    Note:
        所有預約日期限制在未來兩週內。
    """
    # 驗證起始日期
    is_valid, error_msg = _validate_booking_date(sdate, reader_id)
    if not is_valid:
        return {"rescode": "99", "resmsg": error_msg}

    # 驗證結束日期（如果有提供）
    if edate:
        is_valid, error_msg = _validate_booking_date(edate, reader_id)
        if not is_valid:
            return {"rescode": "99", "resmsg": error_msg}

    # 自動取得認證
    success_sid, sid, error_code_sid = _get_system_auth()
    if not success_sid:
        return {"rescode": error_code_sid or "0", "resmsg": sid}

    success_auth, authid, error_code_auth, _ = _get_reader_auth(reader_id)
    if not success_auth:
        return {"rescode": error_code_auth or "0", "resmsg": authid}

    url = f"{BASE_URL}/API_User/timesegsch.aspx"
    data = {
        "sid": sid,
        "authid": authid,
        "spacetype": spacetype,
        "deviceid": deviceid,
        "sdate": sdate
    }

    if edate:
        data["edate"] = edate

    try:
        response = requests.post(url, data=data)
        response.raise_for_status()

        # 解析 XML 回應
        root = ET.fromstring(response.text)
        rescode = root.find('rescode').text if root.find('rescode') is not None else "0"
        resmsg = root.find('resmsg').text if root.find('resmsg') is not None else ""

        if rescode == "1":
            # 解析時段資料
            timeseg_list = []
            for resdata in root.findall('resdata'):
                timeseg_item = {
                    "devicename": resdata.find('devicename').text if resdata.find('devicename') is not None else "",
                    "oncecanbooktime": resdata.find('oncecanbooktime').text if resdata.find('oncecanbooktime') is not None else "",
                    "bookdate": resdata.find('bookdate').text if resdata.find('bookdate') is not None else "",
                    "booktime": resdata.find('booktime').text if resdata.find('booktime') is not None else "",
                    "bookvalue": resdata.find('bookvalue').text if resdata.find('bookvalue') is not None else "",
                    "canbook": resdata.find('canbook').text if resdata.find('canbook') is not None else "0",
                    "closeday": resdata.find('closeday').text if resdata.find('closeday') is not None else "0",
                    "reason": resdata.find('reason').text if resdata.find('reason') is not None else ""
                }
                timeseg_list.append(timeseg_item)

            return {
                "rescode": rescode,
                "resmsg": resmsg,
                "timeseg": timeseg_list
            }
        else:
            return {
                "rescode": rescode,
                "resmsg": resmsg
            }

    except Exception as e:
        return {
            "rescode": "0",
            "resmsg": "請求失敗",
            "error": str(e)
        }


@mcp.tool()
@_retry_on_auth_invalid
def space_add_booking(
    reader_id: str,
    spacetype: str,
    deviceid: str,
    user_ids: Optional[str] = None,
    sdate: Optional[str] = None,
    bookdate: Optional[str] = None,
    booktime: Optional[str] = None
) -> Dict:
    """新增空間/座位預約

    研究小間模式需提供: deviceid, user_ids, bookdate
    時段制模式需提供: deviceid, user_ids, sdate, booktime

    Args:
        reader_id: 讀者證號/學號
        spacetype: 空間類型代碼，來自 space_get_reader_space_types 回傳的 space_types[].spacetype
        deviceid: 來自 space_search_devices 回傳的 devices[].deviceid（API 內部代碼，非座位顯示名稱）
        user_ids: 使用者編號，多筆以逗號分隔 (例: "123,456,789")
        sdate: 預約日期 (時段制必填, 格式: yyyy/MM/dd) - 限制在兩週內(+13天)
        bookdate: 預約日期值 (研究小間必填, 逗號分隔格式 yyyyMMdd, 例: "20130501,20130502") - 所有日期限制在兩週內(+13天)
        booktime: 時段制必填，填入 space_search_timeseg 回傳的 timeseg[].bookvalue（注意：不是 booktime 顯示文字），多筆以逗號分隔

    Returns:
        Dict: 包含以下欄位:
            - rescode: 回應代碼 (0:未知錯誤, 1:成功, 3:authid無效, 4:sid無效, 5:sid過期, 6:資料庫錯誤, 8:卡號為空, 99:其他訊息)
            - resmsg: 訊息
            - isblacklist: 是否違規停權 (0:否, 1:是) - 若為 1 則無法預約

    Note:
        所有預約日期限制在未來兩週內。
        讀者討論室、小團體視聽室、興閱坊討論室需要至少3人才能預約。
    """
    # 驗證預約日期
    if sdate:
        # 時段制模式：驗證 sdate
        is_valid, error_msg = _validate_booking_date(sdate, reader_id)
        if not is_valid:
            return {"rescode": "99", "resmsg": error_msg, "isblacklist": "0"}

    if bookdate:
        # 研究小間模式：驗證所有 bookdate（逗號分隔的多個日期）
        dates = bookdate.split(',')
        for date_str in dates:
            date_str = date_str.strip()
            if date_str:
                is_valid, error_msg = _validate_booking_date(date_str, reader_id)
                if not is_valid:
                    return {"rescode": "99", "resmsg": error_msg, "isblacklist": "0"}

    # 驗證預約人數
    is_valid, error_msg = _validate_min_users(spacetype, user_ids)
    if not is_valid:
        return {"rescode": "99", "resmsg": error_msg, "isblacklist": "0"}

    # 自動取得認證
    success_sid, sid, error_code_sid = _get_system_auth()
    if not success_sid:
        return {"rescode": error_code_sid or "0", "resmsg": sid}

    success_auth, authid, error_code_auth, reader_info = _get_reader_auth(reader_id)
    if not success_auth:
        return {"rescode": error_code_auth or "0", "resmsg": authid}

    # 檢查是否違規停權
    if reader_info and reader_info.get("isblacklist") == "1":
        return {
            "rescode": "2",
            "resmsg": "該使用者違規停權，無法新增預約",
            "isblacklist": "1"
        }

    url = f"{BASE_URL}/API_User/readeraddbook.aspx"
    data = {
        "sid": sid,
        "authid": authid,
        "spacetype": spacetype,
        "deviceid": deviceid
    }

    if user_ids:
        data["userid"] = user_ids
    if sdate:
        data["sdate"] = sdate
    if bookdate:
        data["bookdate"] = bookdate
    if booktime:
        data["booktime"] = booktime

    try:
        response = requests.post(url, data=data)
        response.raise_for_status()

        # 解析 XML 回應
        root = ET.fromstring(response.text)
        rescode = root.find('rescode').text if root.find('rescode') is not None else "0"
        resmsg = root.find('resmsg').text if root.find('resmsg') is not None else ""

        return {
            "rescode": rescode,
            "resmsg": resmsg,
            "isblacklist": reader_info.get("isblacklist") if reader_info else "0"
        }

    except Exception as e:
        return {
            "rescode": "0",
            "resmsg": "請求失敗",
            "error": str(e)
        }


@mcp.tool()
@_retry_on_auth_invalid
def space_get_booking_info(reader_id: str, lang: str = "zh-tw") -> Dict:
    """查詢使用者的預約情況

    Args:
        reader_id: 讀者證號/學號
        lang: 語系 (預設: zh-tw)

    Returns:
        Dict: 包含以下欄位:
            - rescode: 回應代碼
            - resmsg: 訊息
            - bookings: 預約列表 (成功時)
                - bookid: 預約編號
                - spacetype: 空間類型代碼
                - spacetypename: 空間類型名稱
                - locationid: 位置ID
                - zoneid: 區域ID
                - zonename: 區域名稱
                - devname: 設備/座位名稱
                - userid: 使用者ID
                - username: 使用者名稱
                - bookedatetime: 預約時間 (格式: yyyyMMdd HH:mm:ss~HH:mm:ss)
                - usestatus: 使用狀態 (1:尚未簽到, 2:已簽到, 3:已簽退等)
                - statusname: 狀態名稱
                - currdatetime: 當前時間 (格式: yyyy-MM-dd HH:mm:ss)
                - booktimeout: 預約逾時時間
                - itemname: 項目名稱
    """
    # 自動取得認證
    success_sid, sid, error_code_sid = _get_system_auth()
    if not success_sid:
        return {"rescode": error_code_sid or "0", "resmsg": sid}

    success_auth, authid, error_code_auth, _ = _get_reader_auth(reader_id)
    if not success_auth:
        return {"rescode": error_code_auth or "0", "resmsg": authid}

    url = f"{BASE_URL}/RWDAPISSO/GetBookInfo.aspx"
    params = {
        "sid": sid,
        "userid": reader_id,
        "authid": authid,
        "lang": "zh-tw",
        "restype": "json"
    }

    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        result = response.json()[0]

        rescode = result.get("rescode")
        resmsg = result.get("resmsg")

        if rescode == "1" and result.get("resdata"):
            bookings = []
            for booking in result["resdata"]:
                bookings.append({
                    "bookid": booking.get("bookid", ""),
                    "spacetype": booking.get("spacetype", ""),
                    "spacetypename": booking.get("spacetypename", ""),
                    "locationid": booking.get("locationid", ""),
                    "zoneid": booking.get("zoneid", ""),
                    "zonename": booking.get("zonename", ""),
                    "devname": booking.get("devname", ""),
                    "userid": booking.get("userid", ""),
                    "username": booking.get("username", ""),
                    "bookedatetime": booking.get("bookedatetime", ""),
                    "usestatus": booking.get("usestatus", ""),
                    "statusname": booking.get("statusname", ""),
                    "currdatetime": booking.get("currdatetime", ""),
                    "booktimeout": booking.get("booktimeout", ""),
                    "itemname": booking.get("itemname", "")
                })

            return {
                "rescode": rescode,
                "resmsg": resmsg,
                "bookings": bookings
            }
        else:
            return {
                "rescode": rescode,
                "resmsg": resmsg,
                "bookings": []
            }

    except Exception as e:
        return {
            "rescode": "0",
            "resmsg": "請求失敗",
            "error": str(e)
        }


@mcp.tool()
@_retry_on_auth_invalid
def space_delete_booking(reader_id: str, bookid: str, lang: str = "zh-tw") -> Dict:
    """刪除空間/座位預約

    Args:
        reader_id: 讀者證號/學號
        bookid: 來自 space_get_booking_info 回傳的 bookings[].bookid（不可自行猜測或使用其他來源的編號）
        lang: 語系 (預設: zh-tw)

    Returns:
        Dict: 包含以下欄位:
            - rescode: 回應代碼 (0:未知錯誤, 1:成功, 3:authid無效, 4:sid無效, 5:sid過期, 6:資料庫錯誤, 99:其他訊息)
            - resmsg: 訊息
    """
    # 自動取得認證
    success_sid, sid, error_code_sid = _get_system_auth()
    if not success_sid:
        return {"rescode": error_code_sid or "0", "resmsg": sid}

    success_auth, authid, error_code_auth, _ = _get_reader_auth(reader_id)
    if not success_auth:
        return {"rescode": error_code_auth or "0", "resmsg": authid}

    url = f"{BASE_URL}/RWDAPISSO/BookDel.aspx"
    params = {
        "sid": sid,
        "userid": reader_id,
        "authid": authid,
        "lang": lang,
        "restype": "json",
        "bookid": bookid
    }

    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        result = response.json()[0]

        return {
            "rescode": result.get("rescode", "0"),
            "resmsg": result.get("resmsg", "請求失敗")
        }

    except Exception as e:
        return {
            "rescode": "0",
            "resmsg": "請求失敗",
            "error": str(e)
        }


@mcp.tool()
def space_check_reader_status(reader_id: str) -> Dict:
    """檢查讀者狀態（包含是否違規停權）

    Args:
        reader_id: 讀者證號/學號

    Returns:
        Dict: 包含以下欄位:
            - rescode: 回應代碼
            - resmsg: 訊息
            - isblacklist: 是否違規停權 (0:否, 1:是)
            - authid: 認證ID (成功時)
            - expire: 認證到期時間 (成功時)
    """
    success_auth, authid, error_code_auth, reader_info = _get_reader_auth(reader_id)

    if not success_auth:
        return {
            "rescode": error_code_auth or "0",
            "resmsg": authid
        }

    return {
        "rescode": "1",
        "resmsg": "認證成功",
        "authid": reader_info.get("authid") if reader_info else None,
        "expire": reader_info.get("expire") if reader_info else None,
        "isblacklist": reader_info.get("isblacklist") if reader_info else "0"
    }

@mcp.tool()
@_retry_on_auth_invalid
def space_get_holidays(reader_id: str) -> Dict:
    """取得假日與閉館日資訊

    Args:
        reader_id: 讀者證號/學號

    Returns:
        Dict: 包含以下欄位:
            - rescode: 回應代碼
            - resmsg: 訊息
            - holidays: 假日列表 (成功時)
                - holiday: 假日日期 (格式: yyyyMMdd)
                - holidayname: 假日名稱
    """
    success_sid, sid, error_code_sid = _get_system_auth()
    if not success_sid:
        return {"rescode": error_code_sid or "0", "resmsg": sid}

    success_auth, authid, error_code_auth, _ = _get_reader_auth(reader_id)
    if not success_auth:
        return {"rescode": error_code_auth or "0", "resmsg": authid}

    url = f"{BASE_URL}/RWDAPISSO/GetHoliday.aspx"
    params = {
        "sid": sid,
        "userid": reader_id,
        "authid": authid,
        "lang": "zh-tw",
        "restype": "json",
        "bookdate": datetime.now().strftime("%Y/%m/%d")
    }

    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        result = response.json()[0]

        rescode = result.get("rescode")
        resmsg = result.get("resmsg")

        if rescode == "1" and result.get("resdata"):
            def convert_holiday(h):
                date_str = h.get("holiday", "")
                try:
                    ce = f"{date_str[:4]}/{date_str[4:6]}/{date_str[6:]}"
                    roc_year = int(date_str[:4]) - 1911
                    roc = f"{roc_year}/{date_str[4:6]}/{date_str[6:]}"
                except (ValueError, IndexError):
                    ce = date_str
                    roc = date_str
                return {
                    "holiday_CE": ce,
                    "holiday_ROC": roc,
                    "holidayname": h.get("holidayname", "")
                }
            return {
                "rescode": rescode,
                "resmsg": resmsg,
                "holidays": [convert_holiday(h) for h in result["resdata"]]
            }
        else:
            return {
                "rescode": rescode,
                "resmsg": resmsg,
                "holidays": []
            }

    except Exception as e:
        return {
            "rescode": "0",
            "resmsg": "請求失敗",
            "error": str(e)
        }


@mcp.tool()
def space_get_usage_rules(space_name: str = "") -> Dict:
    """查詢圖書館空間的預約及使用規則

    從本地資料庫（定期由爬蟲更新）取得各空間的預約辦法與使用規則說明。

    Args:
        space_name: 空間名稱，可選值為：「自習室」、「研究小間」、「讀者討論室」、
                    「多媒體聆聽席」、「小團體視聽室」、「多媒體創作坊」、
                    「興閱坊愛學區」、「興閱坊討論室」。
                    留空則回傳所有可查詢的空間清單。

    Returns:
        Dict: 該空間的規則內容（content、tables、lists），或所有空間的名稱清單
    """
    data_file = Path(__file__).parent.parent / "data" / "library" / "space_rules.json"

    if not data_file.exists():
        return {"error": "空間規則資料尚未建立，請先執行 runners/run_space_rules.py 更新資料"}

    try:
        with open(data_file, "r", encoding="utf-8") as f:
            rules_data = json.load(f)
    except Exception as e:
        return {"error": f"讀取資料失敗: {e}"}

    spaces = rules_data.get("data", [])
    metadata = rules_data.get("metadata", {})

    if not space_name:
        return {
            "last_updated": metadata.get("last_updated"),
            "spaces": [{"name": s["name"], "url": s["url"]} for s in spaces],
        }

    matched = [
        s for s in spaces
        if space_name in s.get("name", "") or s.get("name", "") in space_name
    ]
    if not matched:
        available = [s["name"] for s in spaces]
        return {"error": f"找不到空間「{space_name}」，可查詢空間：{available}"}

    space = matched[0]
    return {
        "name": space["name"],
        "url": space["url"],
        "content": space.get("content", ""),
        "tables": space.get("tables", []),
        "lists": space.get("lists", []),
        "last_updated": metadata.get("last_updated"),
        "other": "可提前預約日期如14天，這個要包含當天，所以是往後13天"
    }


@mcp.tool()
def space_get_image_paths() -> Dict[str, List[str]]:
    """取得各個空間區域的平面圖圖片路徑對應表

    此工具回傳圖書館各空間區域的平面圖檔案路徑，方便前端顯示圖片，
    讓使用者在預約時可以參考空間位置。

    **使用時機**：
    當使用者查詢可預約空間（使用 space_get_zones 或 space_search_devices）後，
    應主動呼叫此工具獲取對應區域的平面圖路徑，並提供給使用者參考，
    幫助使用者更清楚地了解空間位置和配置。

    **工作流程建議**：
    1. 使用者查詢空間 → 呼叫 space_get_zones 取得區域列表
    2. 自動呼叫此工具 → 取得平面圖路徑
    3. 將平面圖路徑提供給使用者 → 讓使用者參考空間位置後選擇

    Returns:
        Dict[str, List[str]]: 空間區域名稱對應圖片路徑的字典
            - key: 空間區域名稱（如 '讀者討論室'、'自習室' 等）
            - value: 該區域的圖片路徑列表

    Example:
        >>> # 查詢區域後自動顯示平面圖
        >>> zones = space_get_zones(reader_id="123", spacetype="1")
        >>> paths = space_get_image_paths()
        >>> for zone in zones['zones']:
        >>>     zone_name = zone['zonename']
        >>>     if zone_name in paths:
        >>>         print(f"{zone_name} 平面圖：{paths[zone_name]}")
    """
    FRONTEND_URL = os.getenv("FRONTEND_URL")
    return {
        '讀者討論室': [f'{FRONTEND_URL}/img/讀者討論室-2F.png', f'{FRONTEND_URL}/img/讀者討論室-3F.png', f'{FRONTEND_URL}/img/讀者討論室-4F.png', f'{FRONTEND_URL}/img/讀者討論室-5F.png'],
        '多媒體聆賞席': [f'{FRONTEND_URL}/img/多媒體聆賞席.png'],
        '小團體視聽室': [f'{FRONTEND_URL}/img/小團體視聽室.png'],
        '興閱坊討論室': [f'{FRONTEND_URL}/img/興閱坊討論室-學習咨詢室.png', f'{FRONTEND_URL}/img/興閱坊討論室-發表練習室.png'],
        '多媒體創作坊': [f'{FRONTEND_URL}/img/多媒體創作坊.png'],
        '自習室': [f'{FRONTEND_URL}/img/自習室A區.png', f'{FRONTEND_URL}/img/自習室B區.png', f'{FRONTEND_URL}/img/自習室C區.png'],
        '興閱坊愛學區': [f'{FRONTEND_URL}/img/興閱坊愛學區.png']
    }

@mcp.tool()
def get_space_booking_rules() -> str:
    """取得國立中興大學圖書館讀者空間權益與規範總表。

    回傳各類讀者身份對於自習室、討論室、興閱坊、多媒體席位、研究小間的使用權限，
    以及相關限制說明。
    """
    return """# 國立中興大學圖書館：讀者空間權益與規範總表

## 一、 空間管理系統概況
- **預約機制**：採「智慧化自主學習空間管理系統」，支援 14 天（2 星期）前預約。
- **認證方式**：使用學生證或教職員證靠卡（RFID）感應進入，並自動連動照明與冷氣供電。
- **監控設施**：
    - **分貝儀**：討論室音量過大時會自動播放語音警示。
    - **紅外線感應**：閉館時自動偵測空間內是否有人員滯留。

## 二、 空間使用權利對照表

| 讀者身份類別 | 自習室 | 討論室 | 興閱坊 | 多媒體席位 | 研究小間 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **專任教師** | 允許 | 允許 | 允許 | 允許 | 允許 |
| **研究生** | 允許 | 允許 | 允許 | 允許 | 允許 |
| **專任職員** | 限制(1) | 允許 | 允許 | 允許 | 禁止 |
| **大學部學生** | 允許 | 允許 | 允許 | 允許 | 限制(2) |
| **兼任教職員** | 限制(3) | 限制(3) | 限制(3) | 限制(3) | 禁止 |
| **退休教職員** | 禁止 | 禁止 | 允許 | 禁止 | 禁止 |
| **交換學生** | 限制(4) | 限制(5) | 限制(4) | 限制(4) | 禁止 |
| **其他人士** (註6) | 禁止 | 禁止 | 禁止 | 禁止 | 禁止 |

## 三、 權限細節與限制說明

### (1) 專任職員限制
- **技警工友** 身份雖然屬於專任職員，但目前不具備借用自學空間的權限。

### (2) 大學部學生研究小間規範
- **當日借用**：一般大學部學生僅能預約「當日」剩餘的小間席位。
- **長期借用**：僅限「選修論文」之大學部學生可申請長期使用。

### (3) 兼任人員證件要求
- 必須持有效之「教職員證 IC 卡」或「OIA 短期訪問學者卡」方可使用。

### (4) 交換生一般規範
- **華語班 (營) 學員**：不具備借用自習室、興閱坊及多媒體席位之權限。

### (5) 討論室特別限制
- 僅開放「**大陸籍交換學生**」借用讀者討論室。

### (6) 不具備權限之身份
- 以下身份完全禁止借用上述自學空間：休學生、本館志工、校友、非攻讀學位學員（學分班/推廣班）、一般校外人士。
"""


if __name__ == "__main__":
    mcp.run()
