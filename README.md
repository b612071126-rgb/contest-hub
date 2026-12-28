# 个人竞赛网站导航中心

一个单文件、离线可用的响应式导航页，汇总 6 大类共 26 个竞赛与学习网站。

## AI4E-2026 竞赛研究总览

已建立按「前言—章节—实验—阶段总结」组织的公开研究目录：[AI4E-2026 Research Book](ai4e-research/README.md)。该目录区分私有题库、公开实验成果与待审计材料，不在公开页面复制原始题库。

## 本地打开

直接双击 `index.html`，或在浏览器打开：

```
file:///D:/CompetitionHub/index.html
```

无需安装任何依赖，也不需要联网即可打开页面（点击链接时才需要网络）。

## 功能

- 按 6 大类别分区展示网站
- 按网站名称、用途、类别搜索；类别快捷筛选
- 收藏常用网站（顶部「我的收藏」）
- 最近访问记录（顶部「最近访问」，最多 12 条）
- 每个网站显示注册状态、登录状态、链接核验状态
- 「编辑状态」可手动填写已确认的个人主页/题库入口

收藏、最近访问、状态编辑保存在浏览器 localStorage，**不上传、不含邮箱或任何凭据**。

## 状态约定

- 注册状态 / 登录状态初始均为「待确认」，只有本人确认后才填写，不虚构。
- 登录状态是确认时的快照，不是实时状态。
- 链接核验时间 2026-12-22，详见 `tools/site_check_report.md`。

## 目录结构

```
index.html                   导航页（唯一需要部署的文件）
README.md                    本说明
tools/
  sites.tsv                  网站清单原始数据
  check_sites.sh             链接核验脚本
  site_check_results.tsv     首次核验原始输出
  site_check_report.md       核验汇总报告
  preview_desktop.png        桌面端预览
  preview_mobile.png         移动端预览
```

## PNG2SVG 实验预览中心

三栏对照页面：原始 PNG、算法输出 SVG、官方参考 SVG。查看器直接加载原始文件，不将 SVG 转成截图。页面支持本地临时加载 SVG（只在当前浏览器显示，不上传）。

预览入口：https://b612071126-rgb.github.io/contest-hub/png2svg-preview/

已升级为「独立归档 + 最新图片 + 自动索引」：每次上传在同一提交中生成永久 `uploads/NNN.png`、同步覆盖 `uploads/latest.png` 并在 `uploads/manifest.json` 追加记录；页面显示最新编号、历史列表、每张图的 Raw 链接与 SHA256，原三栏预览保留。当前真实图片已归档为 `001.png`，永久 Raw 地址 `https://raw.githubusercontent.com/b612071126-rgb/contest-hub/main/png2svg-preview/uploads/001.png`，固定最新地址 `https://b612071126-rgb.github.io/contest-hub/png2svg-preview/uploads/latest.png`。上传使用使用者本人提供的单仓库最小权限细粒度 Token（或本机 127.0.0.1 API），不写入网页源码或浏览器存储。技术方案、commit、Pages 部署记录与实测证据见 `png2svg-preview/UPLOAD_RECORD.md`。

首次启用 Pages：仓库 Settings → Pages → Build and deployment → Deploy from a branch → Branch 选择 main，Folder 选择 /(root)，保存。启用后页面发布到上面的固定地址。

本机 GitHub CLI 已安装但尚未登录。授权后可执行：

```bash
gh auth login
cd /d/CompetitionHub
git add -A
git commit -m "Init contest navigation hub"
gh repo create contest-hub --public --source=. --remote=origin --push
git branch -M main
git push -u origin main
```

然后在仓库 Settings → Pages → Source 选择 `main` / `/root`，即可获得固定网址
`https://<用户名>.github.io/contest-hub/`。

> 若希望仓库私有，GitHub Pages 需付费方案；公开仓库不会包含邮箱或凭据，页面本身只存本机状态。
