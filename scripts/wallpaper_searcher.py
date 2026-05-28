#!/usr/bin/env python3
"""
元气壁纸搜索器

用法:
    python wallpaper_searcher.py <关键词>           搜索壁纸
    python wallpaper_searcher.py <关键词> -n 10    指定返回数量
    python wallpaper_searcher.py <关键词> -p 2     翻页
    python wallpaper_searcher.py <关键词> -c 1     按分类筛选
    python wallpaper_searcher.py <关键词> --newest 按最新排序
    python wallpaper_searcher.py --list-categories  查看所有分类
"""

import argparse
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
    search_wallpaper,
    get_categories,
    resolve_preview_url,
    resolve_best_url,
)


# ---------------------------------------------------------------------------
# 输出格式化
# ---------------------------------------------------------------------------

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
BLUE = "\033[34m"

try:
    import colorama
    colorama.init()
except ImportError:
    # 回退：Windows 下尝试启用 ANSI；不影响使用
    pass


def print_separator(char="─", width=80):
    print(DIM + char * width + RESET)


def format_count(n):
    if n >= 10000:
        return f"{n/10000:.1f}w"
    return str(n)


def print_wallpaper(item, index=None):
    """打印单张壁纸信息"""
    wid = item.get("wid", "?")
    wname = item.get("wname", "无标题")
    author = item.get("author_name", "未知")
    resolution = item.get("resolution", "?")
    fmt = item.get("format", "?")
    size_kb = item.get("size", 0)
    duration = item.get("duration", 0)
    downloads = item.get("download_count", 0)
    likes = item.get("likes", 0)
    hot = item.get("hot", 0)
    mark = item.get("mark", 0)
    tags = [t["tname"] for t in item.get("tag", [])[:5]]
    wtype = "静态" if item.get("wtype") == 1 else "动态"
    preview_url = resolve_preview_url(item) or "N/A"

    # 标题行
    prefix = f"{GREEN}[{index}]{RESET} " if index is not None else ""
    print(f"{prefix}{BOLD}{CYAN}{wname}{RESET}  {DIM}ID:{wid}{RESET}")
    print(f"  {wtype} | {resolution} | {fmt} | {size_kb}KB"
          + (f" | {duration}s" if duration else ""))
    stars = "★" * mark if mark else "-"
    print(f"  作者: {YELLOW}{author}{RESET}  "
          f"下载:{format_count(downloads)}  点赞:{format_count(likes)}  "
          f"热度:{hot}  质量:{stars}")
    if tags:
        print(f"  标签: {', '.join(tags)}")
    print(f"  预览: {DIM}{preview_url}{RESET}")
    print()


# ---------------------------------------------------------------------------
# 分类展示
# ---------------------------------------------------------------------------

def list_categories():
    """展示所有分类和标签"""
    print(f"\n{BOLD}=== 元气壁纸分类体系 ==={RESET}\n")
    cats = get_categories()
    for cat in cats:
        cid = cat.get("cid")
        cname = cat.get("cname")
        tid = cat.get("tid")
        tname = cat.get("tname")
        tags = cat.get("tags", [])

        if cid is not None:
            print(f"{BOLD}{BLUE}[cid={cid}] {cname}{RESET}")
            for tag in tags:
                print(f"    ├─ [tid={tag['tid']}] {tag['tname']}")
        elif tid is not None:
            print(f"{BOLD}{BLUE}[tid={tid}] {tname}{RESET}  (独立标签)")
        print()


# ---------------------------------------------------------------------------
# 搜索
# ---------------------------------------------------------------------------

def do_search(keyword, page=1, page_size=10, cate_id=0, sort_newest=False):
    print(f"\n{BOLD}搜索: {CYAN}{keyword}{RESET}  页:{page}  每页:{page_size}"
          + (f"  分类:{cate_id}" if cate_id else "")
          + (f"  排序:{'最新' if sort_newest else '最热'}")
          + f"\n{RESET}")
    print_separator()

    result = search_wallpaper(keyword, page=page, page_size=page_size, cate_id=cate_id)
    items = result.get("list", [])
    recommends = result.get("recommend_list", [])
    total = result.get("total", 0)

    if items:
        print(f"{GREEN}搜索结果 {len(items)} 条{RESET}\n")
        for i, item in enumerate(items, 1):
            print_wallpaper(item, i)
    elif recommends:
        print(f"{YELLOW}无精确匹配，显示推荐结果 {len(recommends)} 条{RESET}\n")
        for i, item in enumerate(recommends, 1):
            print_wallpaper(item, i)
    else:
        print(f"{RED}未找到任何结果{RESET}")

    print_separator()
    print(f"{DIM}共 {len(items)} 条搜索结果 + {len(recommends)} 条推荐  |  "
          f"翻页: -p <页码>  |  分类: -c <分类ID>{RESET}\n")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="元气壁纸搜索器 — 搜索动态/静态壁纸",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python wallpaper_searcher.py 风景
  python wallpaper_searcher.py 动漫女生 -n 20
  python wallpaper_searcher.py 星空 -c 2 -p 1
  python wallpaper_searcher.py --list-categories
        """,
    )
    parser.add_argument("keyword", nargs="?", help="搜索关键词")
    parser.add_argument("-n", "--count", type=int, default=10, help="每页数量 (默认10)")
    parser.add_argument("-p", "--page", type=int, default=1, help="页码 (默认1)")
    parser.add_argument("-c", "--category", type=int, default=0, help="分类ID筛选")
    parser.add_argument("--newest", action="store_true", help="按最新排序 (默认最热)")
    parser.add_argument("--list-categories", action="store_true", help="列出所有分类")
    parser.add_argument("--json", action="store_true", help="输出原始JSON")

    args = parser.parse_args()

    if args.list_categories:
        list_categories()
        return

    if not args.keyword:
        parser.print_help()
        print(f"\n{RED}请提供搜索关键词，或用 --list-categories 查看分类{RESET}")
        sys.exit(1)

    if args.json:
        import json
        result = search_wallpaper(args.keyword, page=args.page,
                                  page_size=args.count, cate_id=args.category)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    do_search(args.keyword, page=args.page, page_size=args.count,
              cate_id=args.category, sort_newest=args.newest)


if __name__ == "__main__":
    main()
