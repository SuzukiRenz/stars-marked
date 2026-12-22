# ⭐ Star 收藏库

> SuzukiRenz 的 GitHub Star 收藏展示页：按分类整理，Apple iOS / Liquid Glass 风格界面，每周自动同步，托管在 GitHub Pages。

**在线访问：https://suzukirenz.github.io/stars-marked/**

## 功能

- **iOS 风格 UI**：毛玻璃导航栏、大标题、分组列表、移动端悬浮标签栏与分类抽屉，参考星标里的 Apple HIG / Liquid Glass 设计
- **分类浏览**：一级 + 二级分类简体中文标签，侧栏浏览（移动端为横向 chips + 抽屉），分类按数量排序
- **展开概述**：每个项目都有 Muse 写的简体中文一句话概述，点卡片可展开完整概述、原始描述、全部主题与详情（语言、Star/Fork、许可证、收藏与更新时间），再跳 GitHub 或项目主页
- **搜索与排序**：按名称、描述、主题、语言、分类实时搜索；可按最近收藏、星标数、最近更新、名称排序
- **双视图**：网格卡片 / 紧凑列表；深色模式支持跟随系统 / 浅色 / 深色；中英双语
- **状态徽章**：近 14 天新收藏、已归档仓库一目了然
- **每周同步**：GitHub Actions 每周一北京时间 10:00 自动抓取最新 Star，数据无变化时不产生空提交

## 分类方式（不调用 AI 接口）

旧版本依赖外部 AI 模型接口分类，接口已失效，现已全部清理。现在的分类顺序：

1. `scripts/classifications.json` —— Muse 人工维护的覆盖表，优先级最高
2. 上次数据里已有的分类 —— 保持稳定，不来回跳
3. `scripts/fetch_stars.py` 里的关键词规则 —— 给每周新增的星标兜底
4. 都没命中则归入「待分类」，等下次人工复核时补进覆盖表

中文概述在 `scripts/summaries.json`，同样由 Muse 人工维护；每周新增的星标若还没有概述，页面会先显示原始描述，复核时补上。

想修正某个仓库的分类，往覆盖表里加一行即可：

```json
"owner/repo": ["一级分类", "二级分类"]
```

## 项目结构

```
├── .github/workflows/
│   └── update-stars.yml      # 每周同步工作流
├── docs/                     # GitHub Pages 根目录（main 分支 /docs）
│   ├── index.html            # 展示页面（纯静态，零构建）
│   └── data/stars.json       # 自动生成的分类数据
└── scripts/
    ├── fetch_stars.py        # 抓取 + 规则分类（仅标准库）
    ├── classifications.json  # 人工分类覆盖表
    └── summaries.json        # Muse 写的中文概述表
```

## 本地运行

```bash
git clone https://github.com/SuzukiRenz/stars-marked.git
cd stars-marked

# 抓取并更新数据（无第三方依赖；GITHUB_TOKEN 可选，能提高 API 限额）
GITHUB_USER=SuzukiRenz python3 scripts/fetch_stars.py

# 本地预览
cd docs && python3 -m http.server 8080
# 打开 http://localhost:8080
```

## 部署说明

- GitHub Pages 使用 **Deploy from a branch**：`main` 分支 `/docs` 目录，推送后自动发布
- 工作流不需要任何手动配置的 Secret：`GITHUB_TOKEN` 由 Actions 自动提供，用户名默认取仓库所有者（也可用仓库变量 `GITHUB_USER` 覆盖）
- 手动同步：Actions → ✨ 更新 GitHub Stars → Run workflow

## 许可证

MIT
