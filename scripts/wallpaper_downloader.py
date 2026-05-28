#!/usr/bin/env python3
"""
元气壁纸下载器

用法:
    python wallpaper_downloader.py 699895                   下载单张壁纸（自动选可播放源）
    python wallpaper_downloader.py 699895 --mode preview    仅下载预览视频（标准MP4，可播放）
    python wallpaper_downloader.py 699895 --mode full       下载原版视频（加密，需桌面客户端）
    python wallpaper_downloader.py 699895 --res 4k          指定4K分辨率
    python wallpaper_downloader.py 699895 --preview         同时下载预览图
    python wallpaper_downloader.py 699895 694481 666533     批量下载
    python wallpaper_downloader.py --search 风景 -n 5       搜索并下载前5张
    python wallpaper_downloader.py 699895 --dir ./my_walls  指定保存目录
    python wallpaper_downloader.py 699895 --info            仅显示信息不下载

注意:
    动态壁纸的原版视频(live/*.mp4)是加密的，无法在浏览器或普通播放器中播放。
    预览视频(preview/*.mp4)是标准MP4格式，可以在任何播放器中打开。
    静态壁纸(jpg)和所有预览图均不加密。
"""

import argparse
import os
import re
import sys
import time

# 强制 UTF-8 输出
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(__file__))
from api_client import (
    get_wallpapers_by_ids,
    search_wallpaper,
    resolve_preview_url,
    HEADERS,
    CDN_BASE,
)

import requests
import urllib3
urllib3.disable_warnings()

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

RES_KEY_MAP = {
    "4k": ("video_4k", "preview_video", "4K"),
    "2k": ("video_2k", "preview_video", "2K"),
    "1920": ("video_1920", "preview_video", "1080p"),
    "default": ("video", "preview_video", "默认"),
}
DEFAULT_OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "downloads")

# ---------------------------------------------------------------------------
# 输出
# ---------------------------------------------------------------------------

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"


def sanitize_filename(name):
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip()[:80]


def format_size(size_bytes):
    for unit in ("B", "KB", "MB", "GB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


def check_encryption(url):
    """快速检测 URL 指向的文件是否加密（读取前 64 字节检查 ftyp 头）"""
    try:
        r = requests.get(url, headers=HEADERS, verify=False, timeout=15, stream=True)
        raw = r.raw.read(64)
        r.close()
        content_type = r.headers.get("Content-Type", "")

        if "video" in content_type:
            has_ftyp = b"ftyp" in raw
            return (not has_ftyp), content_type  # True=加密
        elif "image" in content_type:
            # JPEG: FF D8 FF, PNG: 89 50 4E 47, WebP: RIFF, GIF: GIF8
            is_valid = (
                raw[:3] == b"\xff\xd8\xff"  # JPEG
                or raw[:4] == b"\x89PNG"     # PNG
                or raw[:4] == b"RIFF"        # WebP
                or raw[:4] == b"GIF8"        # GIF
            )
            return (not is_valid), content_type
        return False, content_type
    except Exception as e:
        return None, str(e)  # 无法检测


def download_file(url, save_path, label=""):
    """下载单个文件，返回 (success, file_size)"""
    try:
        resp = requests.get(url, headers=HEADERS, verify=False, timeout=120, stream=True)
        resp.raise_for_status()

        total = int(resp.headers.get("content-length", 0))
        downloaded = 0
        start_time = time.time()

        with open(save_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = downloaded / total * 100
                        bar_len = 30
                        filled = int(bar_len * downloaded / total)
                        bar = "#" * filled + "-" * (bar_len - filled)
                        elapsed = time.time() - start_time
                        speed = downloaded / elapsed if elapsed > 0 else 0
                        eta = (total - downloaded) / speed if speed > 0 else 0
                        sys.stdout.write(
                            f"\r  {label} {bar} {pct:5.1f}%  "
                            f"{format_size(downloaded)}/{format_size(total)}  "
                            f"{format_size(speed)}/s  ETA:{eta:.0f}s  "
                        )
                        sys.stdout.flush()

        if total > 0:
            sys.stdout.write("\n")
        return True, downloaded

    except Exception as e:
        print(f"\n  {RED}下载失败: {e}{RESET}")
        if os.path.exists(save_path):
            os.remove(save_path)
        return False, 0


# ---------------------------------------------------------------------------
# URL 解析
# ---------------------------------------------------------------------------

def pick_best_preview_video(item):
    """挑选可用的预览视频 URL（预览视频是标准 MP4，不加密）"""
    for key in ("preview_video",):
        url = item.get(key)
        if url:
            return url, "预览视频"
    return None, None


def pick_full_video(item, resolution="best"):
    """挑选原版视频 URL（可能加密）"""
    if resolution == "best":
        for key in ("video_4k", "video_2k", "video_1920", "video"):
            url = item.get(key)
            if url:
                label = {"video_4k": "4K原版", "video_2k": "2K原版",
                         "video_1920": "1080p原版", "video": "原版"}[key]
                return url, label
        return None, None

    if resolution in RES_KEY_MAP:
        video_key, _, label = RES_KEY_MAP[resolution]
        url = item.get(video_key)
        if url:
            return url, f"{label}原版"
    return None, None


def pick_static_image(item):
    """挑选静态壁纸图片"""
    for key in ("jpg_url", "jpg_1920_url", "preview_jpg"):
        url = item.get(key)
        if url:
            return url, "原图"
    return None, None


def list_available_sources(item):
    """列出所有可下载源及其加密状态"""
    sources = []
    wtype = item.get("wtype", 0)

    if wtype == 0:
        # 动态壁纸：预览视频
        preview_url = item.get("preview_video")
        if preview_url:
            sources.append(("preview_video", "预览视频(标准MP4,可播放)", preview_url, False))

        # 动态壁纸：原版视频
        for key in ("video_4k", "video_2k", "video_1920", "video"):
            url = item.get(key)
            if url:
                label = {"video_4k": "4K原版", "video_2k": "2K原版",
                         "video_1920": "1080p原版", "video": "原版"}[key]
                sources.append((key, f"{label}(加密,需桌面客户端)", url, True))

        # 预览 webp
        webp_url = item.get("preview_gif")
        if webp_url:
            sources.append(("preview_gif", "预览动图(WebP)", webp_url, False))

    else:
        # 静态壁纸
        for key, label in [("jpg_url", "原图"), ("jpg_1920_url", "1920图"),
                           ("mid_jpg_url", "中等图"), ("small_jpg_url", "小图")]:
            url = item.get(key)
            if url:
                sources.append((key, label, url, False))

    return sources


# ---------------------------------------------------------------------------
# 下载逻辑
# ---------------------------------------------------------------------------

def download_wallpaper(item, output_dir, mode="auto", resolution="best",
                       download_preview_img=False, info_only=False):
    """下载一张壁纸

    mode:
        auto    - 自动：优先预览视频，静态壁纸直接下载原图
        preview - 仅预览：只下载标准MP4预览视频
        full    - 原版：下载原版视频（加密警告）
        static  - 仅图片：静态壁纸原图 / 动态壁纸预览图
    """
    wid = item.get("wid", "unknown")
    wname = sanitize_filename(item.get("wname", f"wallpaper_{wid}"))
    wtype = item.get("wtype", 0)
    wtype_label = "静态壁纸" if wtype == 1 else "动态壁纸"
    encrypt_type = item.get("encrypt_type", 0)
    price = item.get("price", 0)

    print(f"\n{BOLD}{'=' * 70}{RESET}")
    print(f"{BOLD}{CYAN}  {item.get('wname', '未知')}{RESET}")
    print(f"{BOLD}{'=' * 70}{RESET}")
    print(f"  ID: {wid}  类型: {wtype_label}  分辨率: {item.get('resolution', '?')}")

    # 加密/付费提示
    if encrypt_type:
        print(f"  {YELLOW} encrypt_type={encrypt_type}  price={price}  → 原版视频已加密{RESET}")

    if item.get("duration"):
        print(f"  大小: {item.get('size', 0)}KB  时长: {item.get('duration')}s  "
              f"作者: {item.get('author_name', '?')}")

    # 列出所有可下载源
    sources = list_available_sources(item)
    if sources:
        print(f"\n  {BLUE}可下载资源:{RESET}")
        for key, label, url, encrypted in sources:
            icon = f"{RED}[加密]{RESET}" if encrypted else f"{GREEN}[可播放]{RESET}"
            print(f"    {icon} {label:30s} {DIM}{url}{RESET}")

    # --- 根据 mode 选择下载 URL ---
    dl_url = None
    dl_label = ""

    if wtype == 1:
        # 静态壁纸：直接下载原图
        dl_url, dl_label = pick_static_image(item)
        if not dl_url:
            print(f"  {RED}无可用图片链接{RESET}")
            return False
    elif mode == "preview":
        dl_url, dl_label = pick_best_preview_video(item)
        if not dl_url:
            print(f"  {RED}无可用预览视频{RESET}")
            return False
    elif mode == "full":
        dl_url, dl_label = pick_full_video(item, resolution)
        if not dl_url:
            print(f"  {RED}无可用原版视频{RESET}")
            return False
    elif mode == "static":
        dl_url = resolve_preview_url(item)
        dl_label = "预览图"
        if not dl_url:
            print(f"  {RED}无可用预览图{RESET}")
            return False
    else:  # auto
        if wtype == 0:
            # 动态壁纸：优先预览视频
            dl_url, dl_label = pick_best_preview_video(item)
            if dl_url:
                print(f"\n  {BLUE}ℹ auto模式: 优先选择预览视频（标准MP4，可播放）{RESET}")
            else:
                dl_url, dl_label = pick_full_video(item, resolution)
                if dl_url:
                    print(f"\n  {YELLOW}⚠ 无预览视频，降级到原版（可能加密）{RESET}")
        else:
            dl_url, dl_label = pick_static_image(item)

    if not dl_url:
        print(f"  {RED}无法解析下载链接{RESET}")
        return False

    # 加密检测
    is_encrypted, ct = check_encryption(dl_url)
    if is_encrypted:
        print(f"\n  {RED}⚠ 此文件已加密！无法在浏览器或普通播放器中播放{RESET}")
        print(f"  {RED}   需要使用元气壁纸桌面客户端才能播放{RESET}")
    elif is_encrypted is False:
        print(f"\n  {GREEN}✓ 文件为标准格式，可正常播放{RESET}")

    # 文件扩展名
    ext = os.path.splitext(dl_url.split("?")[0])[1] or (".mp4" if wtype == 0 else ".jpg")

    filename = f"{wid}_{wname}_{dl_label}{ext}"
    filepath = os.path.join(output_dir, filename)

    if info_only:
        print(f"\n  {YELLOW}[仅查看]{RESET} → {filename}")
        print(f"  {DIM}{dl_url}{RESET}")

        if download_preview_img:
            preview_url = resolve_preview_url(item)
            if preview_url:
                pext = os.path.splitext(preview_url.split("?")[0])[1] or ".jpg"
                pname = f"{wid}_{wname}_preview{pext}"
                print(f"\n  {YELLOW}[仅查看] 预览图:{RESET} {pname}")
                print(f"  {DIM}{preview_url}{RESET}")
        return True

    os.makedirs(output_dir, exist_ok=True)

    print(f"\n  {GREEN}下载 [{dl_label}]:{RESET} {filename}")
    print(f"  {DIM}{dl_url}{RESET}")
    success, size = download_file(dl_url, filepath, label=f"[{dl_label}]")
    if success:
        print(f"  {GREEN}✓ 已保存: {filepath} ({format_size(size)}){RESET}")
    else:
        return False

    # 同时下载预览图
    if download_preview_img:
        preview_url = resolve_preview_url(item)
        if preview_url:
            pext = os.path.splitext(preview_url.split("?")[0])[1] or ".jpg"
            pname = f"{wid}_{wname}_preview{pext}"
            ppath = os.path.join(output_dir, pname)
            print(f"\n  {GREEN}下载 [预览图]:{RESET} {pname}")
            print(f"  {DIM}{preview_url}{RESET}")
            ok, psize = download_file(preview_url, ppath, label="[预览]")
            if ok:
                print(f"  {GREEN}✓ 已保存: {ppath} ({format_size(psize)}){RESET}")

    return True


# ---------------------------------------------------------------------------
# 批量搜索下载
# ---------------------------------------------------------------------------

def search_and_download(keyword, count, output_dir, mode, resolution,
                        download_preview_img, info_only):
    print(f"\n{BOLD}搜索: {CYAN}{keyword}{RESET} → 取前 {count} 条\n")
    result = search_wallpaper(keyword, page_size=count)
    items = result.get("list", [])
    if not items:
        items = result.get("recommend_list", [])
        if items:
            print(f"{YELLOW}无精确匹配，使用推荐结果{RESET}")

    if not items:
        print(f"{RED}搜索无结果{RESET}")
        return

    items = items[:count]
    print(f"{GREEN}共 {len(items)} 条待下载{RESET}")

    wids = [item["wid"] for item in items]
    full_items = get_wallpapers_by_ids(wids)

    success_count = 0
    for item in full_items:
        if download_wallpaper(item, output_dir, mode, resolution,
                              download_preview_img, info_only):
            success_count += 1

    print(f"\n{BOLD}完成: {GREEN}{success_count}{RESET}/{len(full_items)} 张壁纸下载成功\n")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="元气壁纸下载器 — 下载动态/静态壁纸",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
下载模式(--mode):
  auto    自动选择：动态壁纸下载预览视频(标准MP4可播放)，静态壁纸下载原图
  preview 仅预览：只下载预览视频（质量较低但可播放）
  full    原版视频：下载加密原版（需桌面客户端才能播放）
  static  仅图片：静态壁纸原图 / 动态壁纸预览图

示例:
  python wallpaper_downloader.py 699895                     # 自动模式
  python wallpaper_downloader.py 699895 --mode full         # 下载原版(加密)
  python wallpaper_downloader.py 699895 --mode static       # 只要预览图
  python wallpaper_downloader.py 699895 --res 4k --preview  # 指定4K+预览图
  python wallpaper_downloader.py --search 风景 -n 5          # 搜索并下载
  python wallpaper_downloader.py 699895 --info              # 仅查看
        """,
    )
    parser.add_argument("wids", nargs="*", type=int, help="壁纸ID（可多个）")
    parser.add_argument("--search", metavar="关键词", help="搜索并下载")
    parser.add_argument("-n", "--count", type=int, default=5, help="搜索数量")
    parser.add_argument("--mode", choices=("auto", "preview", "full", "static"),
                        default="auto", help="下载模式 (默认: auto)")
    parser.add_argument("--res", choices=("best", "4k", "2k", "1920"),
                        default="best", help="分辨率（full模式用）")
    parser.add_argument("--preview", action="store_true", help="同时下载预览图")
    parser.add_argument("--dir", default=DEFAULT_OUTPUT_DIR,
                        help=f"保存目录 (默认: {DEFAULT_OUTPUT_DIR})")
    parser.add_argument("--info", action="store_true", help="仅显示信息")

    args = parser.parse_args()
    output_dir = os.path.abspath(args.dir)

    if args.search:
        search_and_download(args.search, args.count, output_dir,
                            args.mode, args.res, args.preview, args.info)
        return

    if not args.wids:
        parser.print_help()
        print(f"\n{RED}请提供壁纸ID，或使用 --search 搜索下载{RESET}")
        sys.exit(1)

    print(f"{BOLD}输出目录: {DIM}{output_dir}{RESET}")
    print(f"{BOLD}下载模式: {DIM}{args.mode}{RESET}")

    items = get_wallpapers_by_ids(args.wids)

    if not items:
        print(f"{RED}未找到指定的壁纸{RESET}")
        sys.exit(1)

    success_count = 0
    for item in items:
        if download_wallpaper(item, output_dir, args.mode, args.res,
                              args.preview, args.info):
            success_count += 1

    total = len(items)
    if not args.info:
        print(f"\n{BOLD}完成: {GREEN}{success_count}{RESET}/{total} 张壁纸下载成功")
        print(f"保存位置: {DIM}{output_dir}{RESET}\n")


if __name__ == "__main__":
    main()
