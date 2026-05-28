# 元气壁纸 API 分析 & 工具集

对 [元气壁纸](https://wallpaper.zhhainiao.com) 后端接口的完整逆向分析，以及三个实用工具脚本：搜索器、详情获取器、下载器。

## 项目结构

```
yqbz/
├── docs/
│   ├── 元气壁纸API分析报告.md    # 完整API逆向分析文档
│   └── 元气壁纸关键信息.md       # 早期分析笔记
├── scripts/
│   ├── api_client.py             # 公共API客户端模块
│   ├── wallpaper_searcher.py     # 壁纸搜索器
│   ├── wallpaper_detail.py       # 壁纸详情获取器
│   └── wallpaper_downloader.py   # 壁纸下载器
├── .gitignore
└── README.md
```

## 环境要求

- **Python** >= 3.9
- **依赖**：`requests`, `urllib3`

```bash
pip install requests urllib3
```

可选依赖（彩色终端输出更佳）：

```bash
pip install colorama
```

## 快速开始

### 1. 搜索壁纸

```bash
cd scripts
python wallpaper_searcher.py "风景"                # 搜索壁纸
python wallpaper_searcher.py "动漫" -n 20           # 指定返回20条
python wallpaper_searcher.py --list-categories      # 查看所有分类
python wallpaper_searcher.py "星空" --json          # 输出原始JSON
```

### 2. 查看详情

```bash
python wallpaper_detail.py 699895                  # 单张壁纸完整详情
python wallpaper_detail.py 699895 694481            # 批量查询
python wallpaper_detail.py 699895 --related         # 同时看关联推荐
python wallpaper_detail.py 699895 --json            # 输出原始JSON
```

### 3. 下载壁纸

```bash
# 自动模式（下载可播放的预览视频/图片）
python wallpaper_downloader.py 699895

# 仅下载预览视频（标准MP4，浏览器可播放）
python wallpaper_downloader.py 699895 --mode preview

# 仅下载预览图
python wallpaper_downloader.py 699895 --mode static

# 下载原版（加密，需桌面客户端）
python wallpaper_downloader.py 699895 --mode full --res 4k

# 搜索并下载前5张
python wallpaper_downloader.py --search "风景" -n 5

# 查看信息不下载
python wallpaper_downloader.py 699895 --info

# 批量下载+指定目录+附带预览图
python wallpaper_downloader.py 699895 694481 --dir ./walls --preview
```

### 下载模式说明

| 模式 | 命令 | 说明 |
|------|------|------|
| `auto` | `--mode auto` | 默认，动态壁纸下载预览视频(标准MP4可播放)，静态壁纸下载原图 |
| `preview` | `--mode preview` | 仅下载预览视频，质量较低但浏览器可播放 |
| `full` | `--mode full` | 下载原版视频（加密，需要元气壁纸桌面客户端才能播放） |
| `static` | `--mode static` | 仅下载图片（静态壁纸原图/动态壁纸预览图） |

## 关于视频加密

元气壁纸的原版视频（`live/*.mp4`）是**加密**的，文件头不是标准 MP4 格式，无法在浏览器或普通播放器中播放。只有元气壁纸桌面客户端的 native 播放器才能解密。

以下资源不受限制：
- 预览视频（`preview/*.mp4`）：标准 MP4 格式
- 预览图（`live/*.jpg`）：标准 JPEG
- 预览动图（`preview/*.webp`）：标准 WebP
- 静态壁纸（`static/*.jpg`）：标准 JPEG

## API 概览

| 类别 | 接口 | 说明 |
|------|------|------|
| 搜索 | `POST /v20526/wplive/opensearch/with/ptype` | 关键词搜索 |
| 列表 | `POST /v20903/wplive/list` | 分类浏览（含完整URL） |
| 列表 | `POST /wplive/list/newest` | 最新壁纸 |
| 详情 | `POST /wallpaper/live/detail` | 单张详情（仅MD5） |
| 批量 | `POST /wallpaper/live/list/by/wids` | 批量查询（含URL） |
| 分类 | `POST /wallpaper/live/cate_nav_v2` | 分类导航 |
| 推荐 | `POST /rec/related/list` | 关联推荐 |
| 静态 | `POST /wallpaper/static/list` | 静态壁纸列表 |

Base URL: `https://cdnpcwallpaper.zhhainiao.com`
CDN: `https://img-baofun.zhhainiao.com`

完整分析见 [docs/元气壁纸API分析报告.md](docs/元气壁纸API分析报告.md)

## 免责声明

1. 本项目仅供**学习研究**使用，旨在学习 API 逆向分析、Web 爬虫技术和 Python 编程。
2. 使用者应遵守 `wallpaper.zhhainiao.com` 的 [robots.txt](https://wallpaper.zhhainiao.com/robots.txt) 及相关服务条款。
3. 请**控制请求频率**，不要对服务器造成不必要的负担。
4. 下载的壁纸资源**不得用于商业用途**，其版权归原作者和元气壁纸平台所有。
5. 本项目**不提供任何破解、绕过加密保护**的功能，原版加密视频仅限元气壁纸桌面客户端播放。
6. 使用者需自行承担因使用本项目代码所产生的任何法律责任，项目作者不承担任何连带责任。
