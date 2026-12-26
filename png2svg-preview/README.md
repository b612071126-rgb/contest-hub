# PNG2SVG Preview Center

Public viewer source lives here. The page compares three original files side by side:
1. the original PNG input,
2. the algorithm-generated SVG,
3. the official reference SVG for public sample 001.

The viewer embeds the original files without converting SVG to screenshots. It only scales them for screen display. Open the raw SVG link to inspect the XML source.

## Add a new experiment
1. Copy the generated SVG into `png2svg-preview/assets/experiments/`.
2. Add a new record to `manifest.json` with experiment name, UTC timestamp, source commit/run, and relative output path.
3. Do not overwrite older experiment files. Keep each run immutable.
4. Only publish public sample assets and results permitted for public release. Never publish preliminary/hidden test data.

## Publish
The existing `contest-hub` repository is public. Enable GitHub Pages once in Settings → Pages, select Deploy from a branch → `main` → `/(root)`. The viewer will then be available at:
`https://b612071126-rgb.github.io/contest-hub/png2svg-preview/`

GitHub Pages is public on the internet. See the GitHub documentation before publishing sensitive or restricted content.

## Upload the latest image

The page can upload a PNG / JPG / JPEG / WebP image (≤ 10 MB) directly into `png2svg-preview/uploads/latest.png` via the GitHub Contents API, overwriting the previous image. The stable public URL is:
`https://b612071126-rgb.github.io/contest-hub/png2svg-preview/uploads/latest.png`

GitHub Pages is read-only, so the uploader must paste their own fine-grained token (single repository `contest-hub`, `Contents: Read and write` only) in the page. The token is never written to HTML, JavaScript, repository files, or browser storage. See [UPLOAD_RECORD.md](UPLOAD_RECORD.md) for the design, security rationale, commits, Actions runs and verification evidence.

## 项目管理总览

[打开竞赛项目总览](./dashboard.html)：查看思想记录、实验与 Actions 数量、仓库结构和最近归档活动。
