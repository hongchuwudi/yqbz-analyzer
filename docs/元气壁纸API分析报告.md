# 元气壁纸后端 API 完整分析报告

> 分析时间: 2026-05-28
> 目标网站: https://wallpaper.zhhainiao.com/3000/dynamicWallpaper
> 分析方法: JS 逆向 + API 实测

---

## 1. 整体架构概览

元气壁纸是一个 Vue.js SPA (Single Page Application)，前端托管在 `wallpaper.zhhainiao.com`，后端 API 与静态资源使用独立域名。

### 1.1 域名体系

| 域名 | 用途 | 说明 |
|------|------|------|
| `wallpaper.zhhainiao.com` | Web 前端 | Vue.js SPA 页面 |
| `cdnpcwallpaper.zhhainiao.com` | **主 API** | 所有后端接口的 baseURL |
| `yuanqi-desk.zhhainiao.com` | 备用 API | 同等功能，不同域名 |
| `img-baofun.zhhainiao.com` | **CDN** | 图片/视频/预览资源 |
| `fullstar.zhhainiao.com` | 推广/外部接口 | 对外推广用 API |
| `yuanqi-desk.fe.iweikan.cn` | 开发/测试环境 | 内部开发使用 |

### 1.2 技术栈

- **前端**: Vue.js + Vue Router + Vuex + Axios
- **API 协议**: 全部为 POST 请求，Content-Type: application/json
- **错误追踪**: Sentry (cdnpcwallpaper.zhhainiao.com/87)
- **监控/广告**: mediav.com (feed_ts.js)

---

## 2. API 请求规范

### 2.1 请求头 (Headers)

```http
POST /{endpoint} HTTP/1.1
Host: cdnpcwallpaper.zhhainiao.com
Content-Type: application/json
X-Cf-Device-Id: {设备唯一标识}
X-Cf-Platform: webview
Referer: https://wallpaper.zhhainiao.com/
Origin: https://wallpaper.zhhainiao.com
```

- `X-Cf-Device-Id`: 客户端设备 ID，用于追踪和限流，可为任意 UUID
- `X-Cf-Platform`: 固定值 `webview`（桌面客户端嵌入 WebView）

### 2.2 通用请求体 (Common Body)

部分接口支持嵌套 `common` 参数：

```json
{
  "common": {
    "appid": "pcwallpaper",
    "uid": "",
    "device_id": "",
    "sign": "",
    "ts": 0,
    "platform": "pc",
    "brand": "chrome",
    "ver": "v1"
  }
}
```

实际上大部分接口不需要 `common` 参数即可正常访问，sign 签名校验并非强制。

### 2.3 通用响应格式

```json
{
  "resp_common": {
    "ret": 0,
    "msg": "ok",
    "request_id": "6a17e370-377f6a1a"
  },
  "data": { ... }
}
```

- `ret`: 0 表示成功，非 0 为错误码（如 `4001002` = 需要登录）
- `request_id`: 请求追踪 ID

---

## 3. API 接口清单

### 3.1 动态壁纸 - 列表类

#### 3.1.1 最新壁纸列表

```
POST /wplive/list/newest
```

**请求参数：**

| 参数 | 类型 | 说明 |
|------|------|------|
| page | int | 页码，从 1 开始 |
| page_size | int | 每页数量（最大约 100） |
| cate_id | int | 分类 ID，0=全部 |

**响应字段：** 返回完整的 data.list 数组，每条包含所有图片/视频 URL（参见 [4. 数据模型](#4-壁纸数据模型)）。

---

#### 3.1.2 分类壁纸列表 (v2)

```
POST /v20903/wplive/list
```

**请求参数：**

| 参数 | 类型 | 说明 |
|------|------|------|
| cate_id | int | 分类 ID，0=全部 |
| page | int | 页码 |
| page_size | int | 每页数量 |
| sort_type | int | 排序: 1=最新, 2=最热 |
| tag_id | int | 标签 ID 筛选（可选） |
| resolution_support | int | 分辨率支持标志（Win11 自动设为 0） |

---

#### 3.1.3 壁纸列表 (v1)

```
POST /v20526/wplive/list
```

参数同上，但返回数据格式略有不同（可能缺少部分 URL 字段）。

---

### 3.2 搜索 API

#### 3.2.1 开放搜索（核心搜索接口）

```
POST /v20526/wplive/opensearch/with/ptype
```

这是**核心搜索接口**，支持关键词搜索，自动区分动态壁纸和静态壁纸类型。

**请求参数：**

| 参数 | 类型 | 说明 |
|------|------|------|
| keyword | string | 搜索关键词 |
| page | int | 页码 |
| page_size | int | 每页数量 |
| cate_id | int | 分类筛选（可选，0=全部） |
| ptype | int | 壁纸类型筛选（可选） |
| resolution_support | int | 分辨率支持标志 |

**响应结构：**

```json
{
  "data": {
    "list": [],           // 精确匹配结果（空时触发推荐）
    "recommend_list": [], // 推荐结果（搜索无结果时自动填充）
    "total": 0            // 总数
  }
}
```

**搜索逻辑分析：**
- 当 `list` 为空时，自动返回 `recommend_list` 作为兜底
- 搜索匹配字段包括：`wname`（壁纸名）、`tag.tname`（标签名）、`author_name`（作者名）
- 支持中文关键词，无需编码
- 结果包含 ptype 字段用于区分动态/静态类型

#### 3.2.2 静态壁纸搜索

```
POST /wallpaper/static/search
```

参数格式类似，但需要登录认证才能获取结果。

---

### 3.3 壁纸详情

#### 3.3.1 动态壁纸详情

```
POST /wallpaper/live/detail
```

**请求参数：** `{"wid": 699895}`

**注意：** 此接口返回的数据**不包含完整的图片/视频 URL**，只有 MD5 哈希值。URL 需要通过 CDN 规则自行拼接（见 [6. CDN URL 构造](#6-cdn-url-构造规则)）。

#### 3.3.2 批量查询（按 ID）

```
POST /wallpaper/live/list/by/wids
```

**请求参数：** `{"wids": [699895, 694481, ...]}`

返回完整 URL 的壁纸列表，适用于批量获取。

#### 3.3.3 静态壁纸详情

```
POST /wallpaper/static/detail
```

---

### 3.4 分类与标签

#### 3.4.1 动态壁纸分类导航

```
POST /wallpaper/live/cate_nav_v2
```

**请求参数：** `{}`（空对象）

**响应结构：**

```json
{
  "data": [
    {
      "cid": 2,
      "cname": "风景",
      "tags": [
        {"tid": 11, "tname": "唯美", "tag_icon": ""},
        {"tid": 12, "tname": "星空", "tag_icon": ""}
      ]
    },
    {
      "tid": 109,
      "tname": "4K"
    }
  ]
}
```

分类结构有两种：
- **有 cid 的分类**：包含子标签（tags 数组）
- **纯标签**：仅有 tid/tname，无子标签，直接作为筛选条件

#### 3.4.2 静态壁纸分类导航

```
POST /wallpaper/static/cate_nav_v2
```

#### 3.4.3 主题列表

```
POST /wallpaper/live/themes
POST /wallpaper/live/themes_by_page
```

---

### 3.5 推荐与关联

#### 3.5.1 关联壁纸推荐

```
POST /rec/related/list
```

根据某个壁纸 ID 推荐相似内容。

#### 3.5.2 关注用户的壁纸

```
POST /v1/wallpaper/live/following/list
```

需要登录态。

---

### 3.6 UGC（用户生成内容）

| 接口 | 说明 |
|------|------|
| `POST /v1/ugc/search/user` | 搜索用户 |
| `POST /v1/ugc/author/works` | 作者作品列表 |
| `POST /v1/ugc/likes/paper` | 点赞壁纸 |
| `POST /v1/ugc/likes/paper/list` | 我点赞的壁纸 |
| `POST /v1/ugc/is_likes` | 查询是否已点赞 |
| `POST /v1/ugc/upload/paper/list` | 我的上传列表 |
| `POST /v1/ugc/paper/cancel` | 取消上传 |
| `POST /v1/ugc/paper/up_down` | 顶/踩 |
| `POST /v1/ugc/download/cnt` | 下载计数 |

大部分 UGC 接口需要登录认证（token）。

---

### 3.7 社交/关注

| 接口 | 说明 |
|------|------|
| `POST /fans/following/list` | 关注列表 |
| `POST /fans/follower/list` | 粉丝列表 |
| `POST /fans/following/cancel` | 取消关注 |

---

### 3.8 其他

| 接口 | 说明 |
|------|------|
| `POST /wallpaper/device/token/check` | 设备 Token 校验 |
| `POST /wallpaper/device/offline` | 离线缓存数据 |
| `POST /wallpaper/device/offline/exceed_limit` | 离线缓存限制检查 |
| `POST /popularity/period/list` | 阶段热门榜单 |
| `POST /pc/popularity/author/list` | 热门作者 |
| `POST /balance/get_balances` | 余额查询 |
| `GET /config/get/by/ckey?ckey=popular_authors_frontend` | 前端配置 |
| `POST /v1/free_vip/cfg` | 免费 VIP 配置 |
| `POST /v1/free_vip/active` | 激活免费 VIP |
| `POST /v1/free_vip/set_popup` | VIP 弹窗设置 |
| `POST /v1/specialtopic/live/homeright` | 首页右侧专题 |
| `POST /wallpaper/contest/*` | 壁纸大赛系列接口 |

---

## 4. 壁纸数据模型

### 4.1 动态壁纸完整字段

```json
{
  "wid": 699895,                // 壁纸 ID
  "wname": "动漫系列女",         // 壁纸名称
  "long_wname": "",             // 长名称
  "description": "",            // 描述
  "cate_id": 1,                 // 分类 ID
  "wtype": 0,                   // 类型: 0=动态, 1=静态
  "sub_wtype": 1,              // 子类型
  "tag": [                      // 标签列表
    {"id": 5858, "tname": "动漫女生"},
    {"id": 5053, "tname": "二次元"}
  ],
  "flag_new": 0,                // 是否新壁纸
  "download_count": 11,         // 下载次数
  "likes": 3,                   // 点赞数
  "mobile_likes": 0,            // 移动端点攒数
  "comment_cnt": 0,             // 评论数
  "hot": 4805,                  // 热度分（排序用）
  "mark": 3,                    // 质量等级 (1-5)
  "author_uid": 5618852,        // 作者 UID
  "author_name": "元气壁纸创作者", // 作者昵称
  "author_img": "https://img-baofun.zhhainiao.com/user/avatar/.../...jpg",
  "author_works_cnt": 0,        // 作者作品数
  "author_user_type": 1,        // 作者类型 (1=普通, 3=认证)
  "resolution": "3840*2160",    // 分辨率
  "format": "MP4",              // 格式
  "size": 57,                   // 文件大小(KB)
  "duration": 10,               // 时长(秒)
  "md5": "...",                 // 默认 MD5
  "md5_4k": "...",              // 4K 版本 MD5
  "md5_2k": "...",              // 2K 版本 MD5
  "md5_1920": "...",            // 1920 版本 MD5
  "check_code": "...",          // 校验码
  "check_code_4k": "...",
  "check_code_2k": "...",
  "check_code_1920": "...",
  "price": 0,                   // 价格（0=免费）
  "ptype": 0,                   // 付费类型
  "ptype_start_time": 0,        // 付费开始时间
  "ptype_end_time": 0,          // 付费结束时间

  // === 以下为图片/视频 URL（仅列表接口返回，详情接口无） ===
  "preview_jpg": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/live/{md5}.jpg",
  "preview_jpg_raw": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/live/{md5}.jpg",
  "preview_jpg_mid": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/live/{md5}.jpg",
  "preview_gif": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/preview/{md5}_preview.webp",
  "preview_video": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/preview/{md5}_preview.mp4",
  "video": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/live/{md5}.mp4",
  "video_4k": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/live/{md5}.mp4",
  "video_2k": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/live/{md5}.mp4",
  "video_1920": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/live/{md5}.mp4",
  "snapshot_video": "..."
}
```

### 4.2 静态壁纸额外字段

```json
{
  "jpg_url": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/static/{md5}.jpg",
  "jpg_1920_url": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/static/{md5}.jpg",
  "mid_jpg_url": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/static/{md5}.jpg",
  "small_jpg_url": "https://img-baofun.zhhainiao.com/pcwallpaper_ugc/static/{md5}.jpg"
}
```

### 4.3 壁纸类型枚举

| wtype | 说明 |
|-------|------|
| 0 | 动态壁纸 (Live) |
| 1 | 静态壁纸 (Static) |

| sub_wtype | 说明 |
|-----------|------|
| 0 | 普通 |
| 1 | 动态场景 |
| 3 | 3D 壁纸 |

---

## 5. 搜索功能详解

### 5.1 搜索流程

```
用户输入关键词
    │
    ▼
判断当前页面类型
    ├── /dynamicWallpaper → searchDynamicWallpaper()
    │     └── POST /v20526/wplive/opensearch/with/ptype
    │
    ├── /staticWallpaper → searchStaticWallpaper()
    │     └── POST /wallpaper/static/search
    │
    └── 路由跳转至 /dynamicWallpaper?keyword=xxx
```

### 5.2 搜索请求参数完整示例

```json
{
  "keyword": "风景",
  "page": 1,
  "page_size": 20,
  "cate_id": 0,
  "ptype": 0,
  "resolution_support": 0
}
```

### 5.3 搜索匹配逻辑

通过 JS 源码分析，搜索的后端匹配逻辑为：

1. **关键词匹配**：在 `wname`、`tag[].tname`、`author_name` 中进行模糊匹配
2. **分类筛选**：如果指定 `cate_id`，则限制在该分类下搜索
3. **类型筛选**：通过 `ptype` 区分动态/静态壁纸
4. **兜底推荐**：当搜索结果 `list` 为空时，自动返回 `recommend_list`（热门推荐）
5. **分页支持**：通过 `page`/`page_size` 控制

### 5.4 分类与标签体系

可通过 `/wallpaper/live/cate_nav_v2` 获取完整分类树。每个分类（cid）下包含多个标签（tid/tname），搜索时可以按 `tag_id` 精确筛选。

---

## 6. CDN URL 构造规则

### 6.1 动态壁纸

#### 缩略图/预览

```
https://img-baofun.zhhainiao.com/pcwallpaper_ugc/live/{md5}.jpg
```

#### 预览视频

```
https://img-baofun.zhhainiao.com/pcwallpaper_ugc/preview/{md5}_preview.mp4
```

#### 预览 GIF (WebP)

```
https://img-baofun.zhhainiao.com/pcwallpaper_ugc/preview/{md5}_preview.webp
```

#### 场景壁纸

```
https://img-baofun.zhhainiao.com/pcwallpaper_ugc/scene/{md5}.jpg
https://img-baofun.zhhainiao.com/pcwallpaper_ugc/scene/{md5}_preview.mp4
```

#### 不同分辨率

| 分辨率 | MD5 字段 | 视频字段 |
|--------|----------|----------|
| 4K (3840×2160) | `md5_4k` | `video_4k` |
| 2K (2560×1440) | `md5_2k` | `video_2k` |
| 1080p (1920×1080) | `md5_1920` | `video_1920` |
| 默认 | `md5` | `video` |

### 6.2 静态壁纸

```
缩略图: https://img-baofun.zhhainiao.com/pcwallpaper_ugc/static/{md5}.jpg
小图:   https://img-baofun.zhhainiao.com/pcwallpaper_ugc/static/{md5}.jpg (small_jpg_url)
中图:   https://img-baofun.zhhainiao.com/pcwallpaper_ugc/static/{md5}.jpg (mid_jpg_url)
原图:   https://img-baofun.zhhainiao.com/pcwallpaper_ugc/static/{md5}.jpg (jpg_url/jpg_1920_url)
```

### 6.3 用户头像

```
https://img-baofun.zhhainiao.com/user/avatar/{uid}/{hash}.jpg
```

### 6.4 关键发现：列表接口 vs 详情接口

**重要差异：**

| 接口类型 | 是否返回完整 URL |
|----------|-----------------|
| `/v20903/wplive/list` | 是（含 video, preview_jpg 等） |
| `/wplive/list/newest` | 是 |
| `/wallpaper/live/detail` | **否**（只有 MD5 哈希值） |
| `/wallpaper/live/list/by/wids` | 是 |

**这意味着：**
- 获取壁纸列表时直接用 `/v20903/wplive/list` 即可拿到完整 URL
- 获取单个壁纸详情时，需用 MD5 自行拼接 CDN URL
- 或用 `/wallpaper/live/list/by/wids` 批量获取带 URL 的详情

---

## 7. Python 调用示例

### 7.1 搜索壁纸

```python
import requests

API_BASE = "https://cdnpcwallpaper.zhhainiao.com"
HEADERS = {
    "Content-Type": "application/json",
    "X-Cf-Device-Id": "python-demo-001",
    "X-Cf-Platform": "webview",
    "Referer": "https://wallpaper.zhhainiao.com/",
    "Origin": "https://wallpaper.zhhainiao.com",
}

def search_wallpaper(keyword, page=1, page_size=20):
    """搜索壁纸"""
    r = requests.post(
        f"{API_BASE}/v20526/wplive/opensearch/with/ptype",
        json={"keyword": keyword, "page": page, "page_size": page_size},
        headers=HEADERS
    )
    data = r.json()
    if data["resp_common"]["ret"] == 0:
        items = data["data"]["list"]
        if not items:
            items = data["data"]["recommend_list"]
        return items
    return []

def get_wallpaper_list(cate_id=0, page=1, page_size=20, sort_type=2):
    """获取壁纸列表 (sort_type: 1=最新, 2=最热)"""
    r = requests.post(
        f"{API_BASE}/v20903/wplive/list",
        json={"cate_id": cate_id, "page": page, "page_size": page_size, "sort_type": sort_type},
        headers=HEADERS
    )
    return r.json()["data"]["list"]

def get_categories():
    """获取所有分类和标签"""
    r = requests.post(
        f"{API_BASE}/wallpaper/live/cate_nav_v2",
        json={},
        headers=HEADERS
    )
    return r.json()["data"]

# 使用示例
results = search_wallpaper("风景", page_size=5)
for item in results:
    print(f"[{item['wid']}] {item['wname']}")
    print(f"  预览: {item.get('preview_video', 'N/A')}")
    print(f"  作者: {item['author_name']}, 下载: {item['download_count']}")
```

### 7.2 下载壁纸

```python
def download_wallpaper(wid):
    """下载壁纸（通过列表接口获取完整 URL）"""
    r = requests.post(
        f"{API_BASE}/wallpaper/live/list/by/wids",
        json={"wids": [wid]},
        headers=HEADERS
    )
    items = r.json()["data"]["list"]
    if not items:
        return None

    item = items[0]
    video_url = item.get("video")  # 动态壁纸
    img_url = item.get("preview_jpg")  # 静态预览

    # 下载视频
    if video_url:
        video_data = requests.get(video_url).content
        with open(f"{wid}.mp4", "wb") as f:
            f.write(video_data)
        return f"Downloaded {wid}.mp4"
    return None
```

### 7.3 无需认证的功能清单

以下接口无需登录即可直接访问：

- 壁纸列表：`/v20903/wplive/list`, `/wplive/list/newest`
- 搜索：`/v20526/wplive/opensearch/with/ptype`
- 详情：`/wallpaper/live/detail`
- 批量查询：`/wallpaper/live/list/by/wids`
- 分类导航：`/wallpaper/live/cate_nav_v2`
- 关联推荐：`/rec/related/list`
- 主题列表：`/wallpaper/live/themes`
- 热门作者：`/pc/popularity/author/list`

需要登录的功能（UGC 互动、关注、静态壁纸搜索等）需要携带 token。

---

## 8. 安全与限制分析

### 8.1 认证机制

- 基础浏览功能无认证要求
- UGC 互动（点赞、评论、上传）需要登录态
- Token 通过请求 body 中的 `token` 字段或 Header 传递
- 静态壁纸搜索接口需要认证

### 8.2 请求签名

JS 源码中发现 `sign` 和 `ts` 参数存在于 common 对象中，但**实际测试中未强制校验**。签名机制可能仅在特定高价值接口中启用。

### 8.3 频率限制

未发现明确的 Rate Limit 响应头，但建议控制在合理范围内（每秒 1-5 请求）。

### 8.4 robots.txt

网站前端未阻止爬虫，但 API 域名 (`cdnpcwallpaper.zhhainiao.com`) 应遵守相应规范。

---

## 9. 接口路由对应表 (Vue Router → API)

| Vue 页面路由 | 页面组件 | 主要调用的 API |
|-------------|---------|---------------|
| `/dynamicWallpaper` | ViewDynamicWallpaper | `/v20903/wplive/list`, `/wplive/list/newest` |
| `/staticWallpaper` | ViewStaticWallpaper | `/wallpaper/static/list` |
| `/dynamicSearch` | ViewDynamicSearch | `/v20526/wplive/opensearch/with/ptype` |
| `/searchCenter` | ViewSearchCenter | 综合搜索入口 |
| `/topicDetail/:id` | ViewTopicDetail | `/wallpaper/live/themes_by_page` |
| `/ranklistDetail/:id` | ViewRanklistDetail | `/popularity/period/list` |
| `/authorPersonalPage/:uid` | ViewPersonalPage | `/v1/ugc/author/works` |
| `/wallpaperHome` | ViewWallpaperHome | `/wallpaperHome` |
| `/recommendedStaticPaper` | ViewRecommendedStaticPaper | `/recommendedStaticPaper` |

---

## 10. 总结

### 核心发现

1. **API BaseURL**: `https://cdnpcwallpaper.zhhainiao.com`，所有接口均为 POST + JSON
2. **搜索接口**: `/v20526/wplive/opensearch/with/ptype`，支持关键词、分类、分页搜索
3. **壁纸列表**: `/v20903/wplive/list` 即可获取完整数据（含图片/视频 URL），无需登录
4. **CDN 图片**: `img-baofun.zhhainiao.com` 托管所有壁纸资源
5. **URL 构造**: 列表接口直接返回完整 URL；详情接口仅返回 MD5，需自行拼接
6. **无需认证**: 浏览、搜索、详情功能完全开放，仅 UGC 互动需要登录
7. **分类体系**: 通过 `/wallpaper/live/cate_nav_v2` 获取动态分类树

### API 依赖关系图

```
搜索入口
├── /v20526/wplive/opensearch/with/ptype (关键词搜索)
│   └── 返回 wid[] → /wallpaper/live/list/by/wids (获取完整URL)
│
列表入口
├── /wallpaper/live/cate_nav_v2 (获取分类)
│   └── /v20903/wplive/list (按分类浏览，带完整URL)
│   └── /wplive/list/newest (最新壁纸)
│
详情入口
├── /wallpaper/live/detail (仅MD5，需自行拼接URL)
│
推荐入口
├── /rec/related/list (关联推荐)
├── /pc/popularity/author/list (热门作者)
└── /popularity/period/list (热门榜单)
```
