#!/usr/bin/env python3
"""
元气壁纸详情获取器

用法:
    python wallpaper_detail.py 699895             获取单张壁纸详情
    python wallpaper_detail.py 699895 694481      批量查询
    python wallpaper_detail.py 699895 --related   同时获取关联推荐
    python wallpaper_detail.py 699895 --json      输出原始JSON
"""

import argparse
import json
import sys
import os

# 强制 UTF-8 输出（避免 Windows GBK 编码问题）
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(__file__))
from api_client import (
    get_wallpaper_detail,
    get_wallpapers_by_ids,
    get_related_wallpapers,
    build_preview_url,
    build_preview_video_url,
    build_video_url,
    build_scene_url,
    build_static_url,
    resolve_best_url,
    resolve_preview_url,
    CDN_BASE,
)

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
MAGENTA = "\033[35m"
BLUE = "\033[34m"


def print_field(label, value, indent=2):
    pad = " " * indent
    if value is None or value == "":
        value = DIM + "(无)" + RESET
    print(f"{pad}{BOLD}{label}:{RESET} {value}")


def print_urls(item):
    """打印所有 CDN URL"""
    wtype = item.get("wtype", 0)
    print()
    print(f"  {BOLD}{BLUE}━━━ CDN 资源链接 ━━━{RESET}")

    # 预览图
    for key, label in [
        ("preview_jpg", "预览图"),
        ("preview_jpg_raw", "原始预览"),
        ("preview_jpg_mid", "中等预览"),
    ]:
        url = item.get(key)
        if url:
            print_field(label, f"{DIM}{url}{RESET}")

    # 预览视频 / GIF
    for key, label in [
        ("preview_gif", "预览GIF"),
        ("preview_video", "预览视频"),
        ("preview_web", "网页预览"),
        ("snapshot_video", "快照视频"),
    ]:
        url = item.get(key)
        if url:
            print_field(label, f"{DIM}{url}{RESET}")

    # 不同分辨率视频
    if wtype == 0:
        print(f"\n  {BOLD}{GREEN}━━━ 下载链接（按分辨率）━━━{RESET}")
        for key, res_label in [
            ("video_4k", "4K (3840×2160)"),
            ("video_2k", "2K (2560×1440)"),
            ("video_1920", "1080p (1920×1080)"),
            ("video", "默认"),
        ]:
            url = item.get(key)
            status = f"{GREEN}可用{RESET}" if url else f"{RED}不可用{RESET}"
            print(f"    {res_label:20s} {status}")
            if url:
                print(f"    {'':20s} {DIM}{url}{RESET}")

    # 静态壁纸 URL
    if wtype == 1:
        print(f"\n  {BOLD}{GREEN}━━━ 下载链接（静态壁纸）━━━{RESET}")
        for key, label in [
            ("jpg_url", "原图"),
            ("jpg_1920_url", "1920"),
            ("mid_jpg_url", "中等"),
            ("small_jpg_url", "小图"),
        ]:
            url = item.get(key)
            if url:
                print_field(label, f"{DIM}{url}{RESET}")


def print_detail(item, show_urls=True):
    """打印单张壁纸完整详情"""
    wid = item.get("wid", "?")
    wname = item.get("wname", "无标题")
    wtype = "静态壁纸" if item.get("wtype") == 1 else "动态壁纸"
    sub_wtype_map = {0: "普通", 1: "动态场景", 3: "3D壁纸"}
    sub_wtype = sub_wtype_map.get(item.get("sub_wtype"), "未知")

    print(f"\n{BOLD}{'=' * 70}{RESET}")
    print(f"{BOLD}{CYAN}  {wname}{RESET}")
    print(f"{BOLD}{'=' * 70}{RESET}\n")

    # 基本信息
    print(f"  {BOLD}{BLUE}━━━ 基本信息 ━━━{RESET}")
    print_field("壁纸ID", wid)
    print_field("类型", f"{wtype} / {sub_wtype}")
    print_field("分辨率", item.get("resolution", "?"))
    print_field("格式", item.get("format", "?"))
    print_field("大小", f"{item.get('size', 0)} KB")
    if item.get("duration"):
        print_field("时长", f"{item.get('duration')} 秒")
    print_field("质量评级", ("*" * item.get("mark", 0)) or "-")
    print_field("描述", item.get("description", ""))
    print_field("长名称", item.get("long_wname", ""))

    # 分类与标签
    tags = item.get("tag", [])
    if tags:
        print(f"\n  {BOLD}{BLUE}━━━ 标签 ━━━{RESET}")
        for tag in tags:
            print(f"    [tid={tag['id']}] {tag['tname']}")

    # 热度
    print(f"\n  {BOLD}{BLUE}━━━ 热度数据 ━━━{RESET}")
    print_field("下载次数", item.get("download_count", 0))
    print_field("点赞数", item.get("likes", 0))
    print_field("评论数", item.get("comment_cnt", 0))
    print_field("热度分", item.get("hot", 0))
    print_field("是否新壁纸", "是" if item.get("flag_new") else "否")

    # 作者
    print(f"\n  {BOLD}{BLUE}━━━ 作者信息 ━━━{RESET}")
    author_type_map = {1: "普通用户", 2: "认证作者", 3: "官方认证"}
    print_field("作者", item.get("author_name", "未知"))
    print_field("作者UID", item.get("author_uid", "?"))
    print_field("作者类型", author_type_map.get(item.get("author_user_type"), "未知"))
    print_field("作者作品数", item.get("author_works_cnt", 0))
    print_field("作者头像", f"{DIM}{item.get('author_img', 'N/A')}{RESET}")

    # 付费信息
    price = item.get("price", 0)
    ptype = item.get("ptype", 0)
    if price > 0 or ptype > 0:
        print(f"\n  {BOLD}{YELLOW}━━━ 付费信息 ━━━{RESET}")
        print_field("价格", price)
        print_field("付费类型", ptype)

    # MD5 校验信息
    print(f"\n  {BOLD}{BLUE}━━━ 文件校验 ━━━{RESET}")
    for key, label in [
        ("md5", "默认MD5"),
        ("md5_4k", "4K MD5"),
        ("md5_2k", "2K MD5"),
        ("md5_1920", "1920 MD5"),
    ]:
        v = item.get(key, "")
        if v:
            print_field(label, f"{DIM}{v}{RESET}")
    for key, label in [
        ("check_code", "默认校验码"),
        ("check_code_4k", "4K 校验码"),
        ("check_code_2k", "2K 校验码"),
        ("check_code_1920", "1920 校验码"),
    ]:
        v = item.get(key, "")
        if v:
            print_field(label, f"{DIM}{v}{RESET}")

    # 时间
    for key, label in [
        ("create_time", "创建时间"),
        ("update_time", "更新时间"),
    ]:
        v = item.get(key)
        if v:
            print_field(label, v)

    # CDN 链接（仅当列表接口返回时才有）
    if show_urls and any(item.get(k) for k in ("preview_jpg", "video", "jpg_url")):
        print_urls(item)
    else:
        print(f"\n  {BOLD}{YELLOW}━━━ CDN URL 构造（基于 MD5）━━━{RESET}")
        md5 = item.get("md5", "")
        if md5:
            if item.get("wtype") == 0:
                print_field("预览图", f"{DIM}{build_preview_url(md5)}{RESET}")
                print_field("预览视频", f"{DIM}{build_preview_video_url(md5)}{RESET}")
                print_field("完整视频", f"{DIM}{build_video_url(md5)}{RESET}")
                for key, res in [("md5_4k", "4K"), ("md5_2k", "2K"), ("md5_1920", "1920")]:
                    m = item.get(key)
                    if m:
                        print_field(f"完整视频({res})", f"{DIM}{build_video_url(m)}{RESET}")
            else:
                print_field("图片", f"{DIM}{build_static_url(md5)}{RESET}")

    print()


def show_related(wid, count=10):
    """展示关联壁纸"""
    result = get_related_wallpapers(wid, page_size=count)
    items = result.get("list", [])
    if not items:
        print(f"\n{YELLOW}无关联推荐{RESET}\n")
        return

    print(f"\n{BOLD}{BLUE}━━━ 关联推荐 ({len(items)} 条) ━━━{RESET}\n")
    for i, item in enumerate(items, 1):
        wname = item.get("wname", "?")
        resolution = item.get("resolution", "?")
        author = item.get("author_name", "?")
        print(f"  {GREEN}[{i}]{RESET} {CYAN}{wname}{RESET}  "
              f"{DIM}ID:{item.get('wid')}  {resolution}  {author}{RESET}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="元气壁纸详情获取器 — 查看壁纸完整信息",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python wallpaper_detail.py 699895
  python wallpaper_detail.py 699895 694481 666533
  python wallpaper_detail.py 699895 --related
  python wallpaper_detail.py 699895 --json
        """,
    )
    parser.add_argument("wids", nargs="+", type=int, help="壁纸ID（可多个）")
    parser.add_argument("--related", action="store_true", help="同时获取关联推荐")
    parser.add_argument("-n", "--related-count", type=int, default=10, help="关联推荐数量")
    parser.add_argument("--json", action="store_true", help="输出原始JSON")

    args = parser.parse_args()

    # 批量查询（走含完整 URL 的接口）
    items = get_wallpapers_by_ids(args.wids)

    if not items:
        # 回退到单详情接口
        print(f"{YELLOW}批量接口无数据，尝试单独获取...{RESET}\n")
        for wid in args.wids:
            try:
                item = get_wallpaper_detail(wid)
                if args.json:
                    print(json.dumps(item, ensure_ascii=False, indent=2))
                else:
                    print_detail(item, show_urls=False)
            except Exception as e:
                print(f"{RED}[{wid}] 获取失败: {e}{RESET}")
        return

    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return

    for item in items:
        print_detail(item, show_urls=True)

    # 关联推荐
    if args.related:
        for wid in args.wids:
            show_related(wid, args.related_count)


if __name__ == "__main__":
    main()
