"""
元气壁纸 API 客户端 — 公共模块
Base URL: https://cdnpcwallpaper.zhhainiao.com
CDN:      https://img-baofun.zhhainiao.com
"""

import requests
import urllib3

urllib3.disable_warnings()

API_BASE = "https://cdnpcwallpaper.zhhainiao.com"
CDN_BASE = "https://img-baofun.zhhainiao.com"

HEADERS = {
    "Content-Type": "application/json",
    "X-Cf-Device-Id": "yqbz-tool-001",
    "X-Cf-Platform": "webview",
    "Referer": "https://wallpaper.zhhainiao.com/",
    "Origin": "https://wallpaper.zhhainiao.com",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

# ---------------------------------------------------------------------------
# 底层请求
# ---------------------------------------------------------------------------

def _post(path, data=None, base=API_BASE):
    """发送 POST 请求，返回解析后的 JSON 或抛出异常"""
    url = base + path
    resp = requests.post(url, json=data or {}, headers=HEADERS, verify=False, timeout=30)
    resp.raise_for_status()
    body = resp.json()
    ret = body.get("resp_common", {}).get("ret", -1)
    if ret != 0:
        msg = body.get("resp_common", {}).get("msg", "unknown error")
        raise RuntimeError(f"API error ret={ret}: {msg}")
    return body.get("data", {})


def _get_url(path, base=API_BASE):
    """发送 GET 请求"""
    url = base + path
    resp = requests.get(url, headers=HEADERS, verify=False, timeout=30)
    resp.raise_for_status()
    return resp


# ---------------------------------------------------------------------------
# 分类 & 标签
# ---------------------------------------------------------------------------

def get_categories():
    """获取动态壁纸分类导航"""
    return _post("/wallpaper/live/cate_nav_v2")


def get_static_categories():
    """获取静态壁纸分类导航"""
    return _post("/wallpaper/static/cate_nav_v2")


# ---------------------------------------------------------------------------
# 壁纸列表
# ---------------------------------------------------------------------------

def get_wallpaper_list(cate_id=0, tag_id=None, page=1, page_size=20, sort_type=2):
    """获取动态壁纸列表 (sort_type: 1=最新, 2=最热)"""
    data = {"cate_id": cate_id, "page": page, "page_size": page_size, "sort_type": sort_type}
    if tag_id:
        data["tag_id"] = tag_id
    return _post("/v20903/wplive/list", data)


def get_newest_wallpapers(page=1, page_size=20):
    """获取最新壁纸"""
    return _post("/wplive/list/newest", {"page": page, "page_size": page_size})


def get_static_wallpaper_list(cate_id=0, page=1, page_size=20):
    """获取静态壁纸列表"""
    return _post("/wallpaper/static/list", {"cate_id": cate_id, "page": page, "page_size": page_size})


def get_themes(page=1, page_size=20):
    """获取主题列表"""
    return _post("/wallpaper/live/themes", {"page": page, "page_size": page_size})


# ---------------------------------------------------------------------------
# 搜索
# ---------------------------------------------------------------------------

def search_wallpaper(keyword, page=1, page_size=20, cate_id=0):
    """搜索壁纸（返回 list + recommend_list）"""
    return _post("/v20526/wplive/opensearch/with/ptype", {
        "keyword": keyword,
        "page": page,
        "page_size": page_size,
        "cate_id": cate_id,
    })


# ---------------------------------------------------------------------------
# 详情
# ---------------------------------------------------------------------------

def get_wallpaper_detail(wid):
    """获取单张壁纸详情（仅 MD5，无完整 URL）"""
    return _post("/wallpaper/live/detail", {"wid": wid})


def get_wallpapers_by_ids(wids):
    """批量获取壁纸详情（含完整 URL）→ 直接返回 list"""
    data = _post("/wallpaper/live/list/by/wids", {"wids": wids})
    if isinstance(data, list):
        return data
    return data.get("list", [])


def get_related_wallpapers(wid, page=1, page_size=20):
    """获取关联推荐"""
    return _post("/rec/related/list", {"wid": wid, "page": page, "page_size": page_size})


# ---------------------------------------------------------------------------
# CDN URL 构造
# ---------------------------------------------------------------------------

def build_preview_url(md5):
    """构造预览图 URL"""
    return f"{CDN_BASE}/pcwallpaper_ugc/live/{md5}.jpg"


def build_preview_video_url(md5):
    """构造预览视频 URL"""
    return f"{CDN_BASE}/pcwallpaper_ugc/preview/{md5}_preview.mp4"


def build_video_url(md5):
    """构造完整视频 URL"""
    return f"{CDN_BASE}/pcwallpaper_ugc/live/{md5}.mp4"


def build_scene_url(md5):
    """构造场景壁纸 URL"""
    return f"{CDN_BASE}/pcwallpaper_ugc/scene/{md5}.jpg"


def build_static_url(md5):
    """构造静态壁纸 URL"""
    return f"{CDN_BASE}/pcwallpaper_ugc/static/{md5}.jpg"


def resolve_best_url(item):
    """从壁纸数据中提取最佳下载 URL（优先 video，其次 jpg）"""
    # 动态壁纸
    for key in ("video_4k", "video_2k", "video_1920", "video"):
        url = item.get(key)
        if url:
            return url
    # 静态壁纸
    for key in ("jpg_url", "jpg_1920_url", "preview_jpg"):
        url = item.get(key)
        if url:
            return url
    # 通过 MD5 构造
    md5 = item.get("md5_4k") or item.get("md5")
    if md5:
        if item.get("wtype") == 0:
            return build_video_url(md5)
        return build_static_url(md5)
    return None


def resolve_preview_url(item):
    """从壁纸数据中提取预览图 URL"""
    for key in ("preview_jpg", "preview_jpg_mid", "jpg_url", "small_jpg_url"):
        url = item.get(key)
        if url:
            return url
    md5 = item.get("md5")
    if md5:
        if item.get("wtype") == 1:
            return build_static_url(md5)
        return build_preview_url(md5)
    return None
