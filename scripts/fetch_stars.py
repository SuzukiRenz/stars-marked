#!/usr/bin/env python3
"""抓取 GitHub Star 并生成静态页面数据。

分类不调用任何 AI 模型接口，顺序为：
1. scripts/classifications.json 里 Muse 人工维护的覆盖表
2. 上次数据里已有的分类（保持稳定，不来回跳）
3. 本文件里的关键词规则（给每周新增的星标兜底）
4. 都没命中则归入 Uncategorized，等下次人工复核

只用 Python 标准库，无第三方依赖。
"""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "docs" / "data" / "stars.json"
OVERRIDES_FILE = Path(__file__).resolve().parent / "classifications.json"
SUMMARIES_FILE = Path(__file__).resolve().parent / "summaries.json"

GITHUB_USER = os.environ.get("GITHUB_USER", "SuzukiRenz")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")

# ── 规则分类：(一级, 二级, 关键词) ─────────────────────────────────────────────
# 关键词在 full_name + description + topics 里做小写匹配，顺序即优先级。
RULES = [
    ("Networking & Protocol", "Proxy & Gateway",
     ["sing-box", "xray", "v2ray", "shadowsocks", "hysteria", "trojan", "vless",
      "proxy panel", "proxy", "clash", "mihomo", "surge", "quantumult", "loon",
      "分流", "代理", "节点订阅", "机场"]),
    ("Networking & Protocol", "VPN",
     ["wireguard", "tailscale", "vpn", "openvpn", "zerotier", "headscale"]),
    ("AI / Machine Learning", "AI Gateway",
     ["ai gateway", "llm gateway", "openai-compatible", "openai compatible",
      "api gateway for", "模型网关", "中转站"]),
    ("AI / Machine Learning", "AI Agent",
     ["ai agent", "ai-agent", "coding agent", "agent skills", "claude code",
      "codex", "mcp server", "mcp-server", "personal assistant", "openclaw",
      "智能体", "agent harness"]),
    ("AI / Machine Learning", "Prompt Engineering",
     ["prompt engineering", "prompt optimizer", "prompt-optimizer", "提示词"]),
    ("AI / Machine Learning", "LLM / Chat",
     ["llm", "chatgpt", "large language model", "大模型", "chatbot", "聊天机器人"]),
    ("AI / Machine Learning", "Computer Vision",
     ["computer vision", "object detection", "image recognition", "ocr", "yolo"]),
    ("AI / Machine Learning", "Audio & Speech",
     ["text-to-speech", "speech recognition", "tts", "whisper", "语音合成"]),
    ("Mobile Development", "iOS",
     ["ios", "iphone", "ipad", "swiftui", "trollstore", "mobilegestalt", "越狱"]),
    ("Mobile Development", "Android",
     ["android", "apk", "magisk", "xposed", "shizuku"]),
    ("Security", "Reverse Engineering",
     ["reverse engineering", "decompiler", "ghidra", "逆向"]),
    ("Security", "Penetration Testing",
     ["penetration testing", "pentest", "渗透", "exploit", "vulnerability scanner"]),
    ("Security", "Secret Management",
     ["secret management", "vault for", "credential manager", "password manager"]),
    ("DevOps & Infrastructure", "Monitoring",
     ["monitoring", "uptime", "server monitor", "探针", "监控面板", "status page"]),
    ("DevOps & Infrastructure", "Container & K8s",
     ["kubernetes", "k8s", "docker", "container runtime", "容器"]),
    ("DevOps & Infrastructure", "Server Management",
     ["server management", "webssh", "ssh client", "服务器管理", "运维面板"]),
    ("DevOps & Infrastructure", "CI/CD",
     ["ci/cd", "github actions", "continuous integration", "流水线"]),
    ("Media & Entertainment", "Video & Streaming",
     ["video player", "streaming", "movie", "影视", "播放器", "iptv", "弹幕", "番剧"]),
    ("Media & Entertainment", "Anime",
     ["anime", "manga", "动漫", "漫画"]),
    ("Game Development", "Game Automation",
     ["game automation", "自动每日", "游戏脚本", "一条龙"]),
    ("Game Development", "Game Tool",
     ["game engine", "游戏引擎", "minecraft", "steam 工具", "游戏工具"]),
    ("Developer Tools", "CLI Tool",
     ["cli tool", "command line", "命令行工具", "terminal tool"]),
    ("Developer Tools", "Code Editor / IDE",
     ["code editor", "ide", "编辑器"]),
    ("Web Development", "Static Site",
     ["static site", "blog theme", "博客主题", "静态站", "hugo", "hexo"]),
    ("Web Development", "UI Component Library",
     ["ui component", "component library", "design system", "组件库"]),
    ("Web Development", "Frontend Framework",
     ["frontend framework", "前端框架", "react framework", "vue framework"]),
    ("Data Engineering", "Dataset",
     ["dataset", "数据集"]),
    ("Data Engineering", "Data Visualization",
     ["data visualization", "dashboard", "数据可视化", "图表"]),
    ("Learning Resource", "Awesome List",
     ["awesome list", "awesome-", "精选列表"]),
    ("Learning Resource", "Tutorial",
     ["tutorial", "教程", "roadmap", "学习路线", "course", "课程"]),
    ("Productivity & Utility", "File Management",
     ["file manager", "网盘", "文件管理", "alist", "webdav", "下载器", "downloader"]),
    ("Productivity & Utility", "Automation",
     ["automation", "自动签到", "自动任务", "签到", "脚本合集"]),
    ("Productivity & Utility", "Note-taking",
     ["note-taking", "笔记", "markdown editor"]),
]

# 旧分类名归一化，避免同一概念两个一级分类
CATEGORY_ALIASES = {
    "API & REST": ("Web Development", "API & REST"),
}


def classify_by_rules(repo):
    text = " ".join([
        repo["full_name"],
        repo.get("description") or "",
        " ".join(repo.get("topics") or []),
    ]).lower()
    for category, subcategory, keywords in RULES:
        if any(kw in text for kw in keywords):
            return category, subcategory
    return None, None


def fetch_all_stars(username):
    """分页抓取全部 Star。star+json 媒体类型会带上真实的 starred_at。"""
    stars = []
    page = 1
    while True:
        url = (f"https://api.github.com/users/{username}/starred"
               f"?per_page=100&page={page}")
        request = urllib.request.Request(url, headers={
            "Accept": "application/vnd.github.star+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "stars-marked-fetcher",
            **({"Authorization": f"Bearer {GITHUB_TOKEN}"} if GITHUB_TOKEN else {}),
        })
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                batch = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise SystemExit(f"GitHub API 请求失败：HTTP {exc.code} {exc.reason}（{url}）")
        if not batch:
            break
        stars.extend(batch)
        print(f"  第 {page} 页：{len(batch)} 个（累计 {len(stars)}）")
        if len(batch) < 100:
            break
        page += 1
    return stars


def parse_repo(item):
    raw = item.get("repo", item)
    return {
        "id": raw["id"],
        "full_name": raw["full_name"],
        "name": raw["name"],
        "owner": raw["owner"]["login"],
        "html_url": raw["html_url"],
        "description": raw.get("description") or "",
        "homepage": raw.get("homepage") or "",
        "topics": raw.get("topics") or [],
        "language": raw.get("language") or "",
        "stars": raw.get("stargazers_count", 0),
        "forks": raw.get("forks_count", 0),
        "archived": bool(raw.get("archived")),
        "license": (raw.get("license") or {}).get("spdx_id") or "",
        "updated_at": raw.get("updated_at", ""),
        "starred_at": item.get("starred_at", ""),
        "category": None,
        "subcategory": None,
        "summary_zh": "",
    }


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def main():
    overrides = {
        name.lower(): tuple(pair)
        for name, pair in load_json(OVERRIDES_FILE, {}).items()
        if not name.startswith("_") and isinstance(pair, list) and len(pair) == 2
    }
    summaries = {
        name.lower(): text
        for name, text in load_json(SUMMARIES_FILE, {}).items()
        if not name.startswith("_") and isinstance(text, str) and text.strip()
    }
    existing_data = load_json(DATA_FILE, {})
    existing = {r["id"]: r for r in existing_data.get("repos", [])}

    print(f"[GitHub] 抓取 @{GITHUB_USER} 的 Star…")
    repos = [parse_repo(item) for item in fetch_all_stars(GITHUB_USER)]
    print(f"[GitHub] 共 {len(repos)} 个")

    stats = {"override": 0, "kept": 0, "rules": 0, "uncategorized": 0}
    for repo in repos:
        old = existing.get(repo["id"], {})
        repo["summary_zh"] = (summaries.get(repo["full_name"].lower())
                              or old.get("summary_zh") or "")
        if not repo["starred_at"]:
            repo["starred_at"] = old.get("starred_at", "")
        override = overrides.get(repo["full_name"].lower())
        if override:
            repo["category"], repo["subcategory"] = override
            stats["override"] += 1
        elif old.get("category") and old["category"] != "Uncategorized":
            category, subcategory = old["category"], old.get("subcategory") or "General"
            if category in CATEGORY_ALIASES:
                category, subcategory = CATEGORY_ALIASES[category]
            repo["category"], repo["subcategory"] = category, subcategory
            stats["kept"] += 1
        else:
            category, subcategory = classify_by_rules(repo)
            if category:
                repo["category"], repo["subcategory"] = category, subcategory
                stats["rules"] += 1
            else:
                repo["category"], repo["subcategory"] = "Uncategorized", "General"
                stats["uncategorized"] += 1

    repos.sort(key=lambda r: r["starred_at"], reverse=True)

    categories = {}
    for repo in repos:
        categories.setdefault(repo["category"], {}).setdefault(
            repo["subcategory"], []).append(repo["id"])
    # 一级、二级都按数量从多到少，页面侧栏直接按这个顺序渲染
    categories = {
        cat: dict(sorted(subs.items(), key=lambda kv: -len(kv[1])))
        for cat, subs in sorted(
            categories.items(),
            key=lambda kv: (kv[0] == "Uncategorized",
                            -sum(len(ids) for ids in kv[1].values())),
        )
    }

    new_ids = {r["id"] for r in repos} - set(existing)
    removed = len(set(existing) - {r["id"] for r in repos})
    print(f"[差异] 新增 {len(new_ids)} · 移除 {removed}")
    covered = sum(1 for r in repos if r["summary_zh"])
    print(f"[概述] 中文概述覆盖 {covered}/{len(repos)}")
    print(f"[分类] 人工覆盖 {stats['override']} · 沿用旧分类 {stats['kept']} · "
          f"规则 {stats['rules']} · 未分类 {stats['uncategorized']}")
    for repo in repos:
        if repo["id"] in new_ids:
            print(f"  + {repo['full_name']} → {repo['category']} / {repo['subcategory']}")

    output = {
        "meta": {
            "user": GITHUB_USER,
            "total": len(repos),
            "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "category_count": len(categories),
            "classifier": "manual-overrides + rules (no AI API)",
        },
        "categories": categories,
        "repos": repos,
    }

    # 数据没变就不重写，避免每周产生一个只改时间戳的空提交
    comparable_old = {k: v for k, v in existing_data.items() if k != "meta"}
    comparable_new = {k: v for k, v in output.items() if k != "meta"}
    if comparable_old == comparable_new and existing_data.get("meta", {}).get("user") == GITHUB_USER:
        print("[完成] 数据无变化，不重写 stars.json")
        return

    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    tmp.replace(DATA_FILE)
    print(f"[完成] {len(repos)} 个仓库 · {len(categories)} 个分类 → {DATA_FILE}")


if __name__ == "__main__":
    sys.exit(main())
