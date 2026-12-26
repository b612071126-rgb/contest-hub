# PNG2SVG 预览页 GitHub 原生图片上传实施记录

记录日期：2026-12-26（UTC+8）
仓库：`https://github.com/b612071126-rgb/contest-hub`（默认分支 `main`，公开仓库）
预览页：`https://b612071126-rgb.github.io/contest-hub/png2svg-preview/`
稳定公开图片地址：`https://b612071126-rgb.github.io/contest-hub/png2svg-preview/uploads/latest.png`

## 1. 采用的技术方案及原因

**方案：静态页面 + 用户自带最小权限细粒度 Token + GitHub Contents API 覆盖写入固定文件。**

- 上传目标固定为 `png2svg-preview/uploads/latest.png`，每次上传覆盖上一张，不累积历史图片。
- 浏览器校验 PNG / JPG / JPEG / WebP（扩展名 + MIME + 文件头魔数）与 10 MB 上限；非 PNG 图片在浏览器内转为 PNG 后提交，确保固定 `.png` 地址的 `Content-Type` 始终正确；PNG 原样提交。
- `GET /repos/{owner}/{repo}/contents/{path}` 获取当前 blob `sha`，`PUT` 携带 `sha` 原子覆盖；遇到 `409` 自动重读一次 `sha` 重试。
- 页面 CSP 限制 `connect-src 'self' https://api.github.com`，任何 token 只可能发往 GitHub 官方 API。
- Token 仅由使用者本人在页面中填写、仅存于当前标签页内存（输入框提交后立即清空，不写 localStorage / sessionStorage / Cookie / 源码），页面提供「清除令牌」按钮。
- 页面显示 commit SHA 与链接；提交成功后按 `?v=<commit-sha>` 缓存失效加载图片并轮询 Pages 部署，失败给出具体 HTTP 错误，不假装成功。
- 重新打开页面时用按分钟变化的 `?v=` 参数加载，避免浏览器/CDN 缓存旧图，且不依赖未认证的 GitHub API（实测共享 IP 会触发 60 次/小时限流）。

**为什么不使用其他方案：**

| 方案 | 结论 | 依据 |
|---|---|---|
| GitHub App OAuth 网页授权 | 不可行（纯静态） | GitHub App/OAuth 授权码换取用户 Token 需要 `client_secret`；PKCE 并不免除该密钥。把密钥写进前端 HTML 等于公开泄露，违反安全要求。 |
| GitHub App Device Flow | 浏览器端不可行 | 实测 `OPTIONS https://github.com/login/device/code` 与 `OPTIONS https://github.com/login/oauth/access_token` 均返回 `404`，无 CORS 响应头，浏览器无法完成令牌交换。 |
| GitHub Actions `workflow_dispatch` 作中间层 | 不采用 | 触发 workflow 仍需具备 `actions:write` 的凭证；图片需作为 input 传递，无法可靠承载 10 MB 图片，且增加复杂度。 |
| 匿名免授权上传 | 不可能 | GitHub Pages 是只读静态托管；GitHub 没有任何匿名可写仓库端点。声称无需凭证的方案必然隐藏了令牌或依赖第三方服务。 |
| Cloudflare Worker + R2 | 清理 | 原仓库已有后端脚手架与部署工作流，但无 Cloudflare Secrets、未部署、页面引用的 `backend-config.json` 为 404，属于冲突的失效入口，按要求清理。 |

**实测 CORS 证据**：`OPTIONS https://api.github.com/repos/.../contents/...` 返回 `204`，`Access-Control-Allow-Origin: *`，允许 `Authorization` 与 `Content-Type` 头及 `PUT` 方法，因此浏览器可安全直连官方 API。

## 2. 修改文件列表

| 文件 | 操作 |
|---|---|
| `png2svg-preview/index.html` | 重写上传区与脚本：GitHub Contents API 上传、Token 输入框、类型/魔数/大小校验、PNG 归一化、缓存失效、错误映射、CSP；**原有实验索引与三栏预览功能全部保留** |
| `png2svg-preview/backend/worker.js` | 删除（未部署的 Cloudflare 后端代码） |
| `png2svg-preview/backend/wrangler.toml` | 删除（未部署的 Cloudflare 配置） |
| `.github/workflows/deploy-png2svg-image-api.yml` | 删除（未部署的 Cloudflare 部署工作流） |
| `png2svg-preview/uploads/latest.png` | 新增/覆盖（当前为端到端测试图，将被下一次真实上传覆盖） |
| `png2svg-preview/UPLOAD_RECORD.md` | 新增（本记录） |
| `png2svg-preview/README.md` | 补充上传入口与安全说明 |
| `README.md` | 补充上传入口与实施记录链接 |

## 3. GitHub Commit

| Commit | 说明 |
|---|---|
| `0422b03` | 替换未部署 Cloudflare 后端为 GitHub 原生上传实现，清理冲突配置 |
| `ebb2f06` | 通过 Contents API 实测写入首张测试图（commit message: `chore(png2svg-preview): update latest uploaded image`） |
| `bdaa71b` | 移除页面加载时的未认证 API 调用，避免共享 IP 触发 403 限流 |
| `a580bf86ad5912db23f33e35301f5c9e25240bb1` | 通过真实浏览器点击「上传并显示」覆盖写入第二张测试图 |

## 4. Actions 运行记录（Pages 部署）

| Run ID | Head SHA | 结果 |
|---|---|---|
| `51937754352` | `0422b037` | cancelled（被后续提交取代） |
| `51937818921` | `ebb2f061` | completed / success |
| `51938353816` | `bdaa71b9` | completed / success |
| `51938849941` | `a580bf86` | completed / success |

## 5. 上传测试结果

1. **API 路径实测（与页面相同端点）**：`GET` 返回 404（首次）→ `PUT` 返回 `201`，commit `ebb2f06`，内容 `latest.png` 10190 字节，SHA256 `a3aef6f5…f872`。
2. **真实浏览器端到端实测**：使用无头 Edge 打开线上预览页，通过 CDP 设置文件输入并点击 `#uploadButton`，使用维护者本机会话凭证（未写入仓库/HTML）：
   - 无 Token 校验提示：`请先在下方输入你自己的 contest-hub 细粒度 Token…`（正确阻止）；
   - 上传后页面状态：`上传成功：GitHub 提交 a580bf86ad59 已部署，页面已显示最新图片。`；
   - 提交信息：`最近提交：a580bf86ad59`，commit `a580bf86ad5912db23f33e35301f5c9e25240bb1` 仅含 `png2svg-preview/uploads/latest.png`；
   - 输入框提交后已清空，Token 未写入浏览器存储；
   - 测试图 SHA256 `eeca43a4031ac78d2cbd1142e9ece766d2a4a8459d209c5c16968441ae1badd6`（10180 字节）。
3. **重新打开原网址**：线上页面 HTTP 200，`#sharedImage` 为 `display:block`，`src` 指向 `latest.png?v=<分钟参数>`，占位提示 `display:none`；原有 `EXP-002` 实验索引与三栏预览正常渲染。

## 6. 图片公开访问测试结果（外部匿名访问）

- 请求：`https://b612071126-rgb.github.io/contest-hub/png2svg-preview/uploads/latest.png?v=a580bf86ad5912db23f33e35301f5c9e25240bb1`
- 无任何 `Authorization` 头：`HTTP 200`，`Content-Type: image/png`，10180 字节，SHA256 与上传测试图逐字节一致。
- 说明：稳定地址不带 `?v=` 同样可匿名访问；`?v=` 仅用于绕过浏览器与 CDN 缓存。

## 7. 尚未解决的问题 / 未验证项

- **【未验证】ChatGPT 实际读取图片**：已验证图片为公开静态 URL、无需登录即可匿名读取且内容与上传文件一致，但没有在 ChatGPT 会话中实际发起读取，不能声称已通过 ChatGPT 验收。
- **上传需使用者本人授权（跨设备场景）**：由于 GitHub Pages 只读且不允许匿名写入，跨设备上传需自行创建仅授权 `contest-hub`、仅 `Contents: Read and write` 的细粒度 Token 并粘贴到页面。Token 不会进入仓库源码或聊天记录。本机免 Token 替代方案见第 9 节。
- **Git 历史体积**：虽然目录只保留一张 `latest.png`，每次覆盖仍会在 Git 历史中留下 blob，长期高频上传会使仓库体积增长。
- **Pages 部署延迟**：提交通常数十秒内生效；若超时，页面会明确提示「提交成功但 Pages 尚未生效」，不会假报成功。

## 8. 如何使用（方式二：跨设备 Token 上传）

1. 打开 `https://b612071126-rgb.github.io/contest-hub/png2svg-preview/`
2. 点击页面中的「仅针对 contest-hub 的细粒度 Token」链接，Repository access 仅选 `contest-hub`，Permissions 仅选 `Contents: Read and write`，生成并复制 Token。
3. 在页面选择 PNG / JPG / JPEG / WebP（≤10 MB），粘贴 Token，点击「上传并显示」。
4. 成功后页面显示最新图片与 commit 链接；复制稳定公开地址 `https://b612071126-rgb.github.io/contest-hub/png2svg-preview/uploads/latest.png` 即可给外部读者（含 ChatGPT）访问。

## 9. 补充：本机 127.0.0.1 上传 API（免粘贴 Token，推荐在本人电脑使用）

### 9.1 技术方案与原因

用户在实际使用中遇到细粒度 Token 的字符集与权限配置问题。为在保证「不购买云服务器、不用第三方、不把凭证写入公开仓库/网页」的前提下免粘贴 Token，新增**本机回环上传 API**：

- 脚本 `png2svg-preview/tools/contest_hub_upload_api.py` 仅绑定 `127.0.0.1:8765`，公开仓库中的脚本不含任何凭证（已核查无 `ghp_` / `github_pat_` / `gho_` / `ghu_` 字符串）。
- 每次请求时通过本机 `gh auth token` 读取已登录的 GitHub CLI 会话凭证，**只存在于 Python 进程内存**，不写文件、不写日志、不返回前端；请求完成后不缓存。
- 服务端独立执行与前端一致的校验：扩展名、10 MB 上限、文件头魔数（PNG/JPEG/WebP）、非 PNG 用 Pillow 转 PNG（≤20 MB）、base64 合法性。
- 只调用同一个 GitHub Contents API 端点，覆盖写入 `png2svg-preview/uploads/latest.png`；返回 commit SHA、提交链接与带 `?v=<commit-sha>` 的公开图片地址；失败返回具体错误 JSON，不假成功。
- 自带同源上传页 `http://127.0.0.1:8765/`，无需任何 Token 即可选图上传。

### 9.2 浏览器实测发现的限制（重要）

- 公网 HTTPS 页面 `https://b612071126-rgb.github.io/...` 向 `http://127.0.0.1:8765/health` 发起 `fetch` 时，Edge 报 `net::ERR_FAILED`（Private Network Access / 混合内容策略），本机服务端未收到请求；页面 CSP 无违规记录（已允许 `http://127.0.0.1:8765`），因此**公网预览页无法自动直连本机 API**。
- 页面已据此修正说明与错误提示：推荐直接打开 `http://127.0.0.1:8765/` 上传；跨设备仍用第 8 节的 Token 方式。保留前端自动探测分支，仅在浏览器策略允许的环境中生效。

### 9.3 修改文件与 Commit

| 文件 | 操作 |
|---|---|
| `png2svg-preview/tools/contest_hub_upload_api.py` | 新增本机上传 API（无凭证） |
| `png2svg-preview/index.html` | CSP 增补 `http://127.0.0.1:8765`；增加本机 API 优先探测分支与诚实的使用说明；修正 Token 字符集前置校验（避免 `non ISO-8859-1 code point` 英文异常）与 403 细粒度 PAT 权限指引 |
| `png2svg-preview/UPLOAD_RECORD.md` | 追加本节与实测证据 |

相关 Commit：`6ffb3b2`（Token 字符集前置校验）、`417bb78`（403 权限指引细化）、`bc5134f`（本机 API 对接与 CSP），以及本记录对应的最终提交。

### 9.4 实测证据（本机 API 免 Token）

- 健康检查：`GET http://127.0.0.1:8765/health` → `200`，`repo=b612071126-rgb/contest-hub`，`target=png2svg-preview/uploads/latest.png`。
- 真实浏览器端到端：无头 Edge 打开 `http://127.0.0.1:8765/`，CDP 设置文件输入并点击「上传并显示」，**未向浏览器传入任何 Token**：
  - `POST /upload` 返回 `200`，页面状态 `已完成：7010b79b54b8 已部署`；
  - 页面内 `<img>` 成功加载公开地址图片（960×360）；
  - GitHub commit `7010b79b54b863bede8edba263c70f64c9fa8681`，仅含 `png2svg-preview/uploads/latest.png`；
  - Pages 构建 `51951217785`；公开地址匿名 GET 返回 `HTTP 200`、`image/png`、11630 字节，SHA256 `b524ffdc4f387f2354622feb6330f4aeb00b7bd275c259b028630f277002b39e`，与测试图逐字节一致。
- 失败路径：公网页面直接点击且未运行本机 API / 未提供 Token 时，显示明确中文指引，不假报成功。

### 9.5 限制与未验证项

- 本机 API 需要这台电脑保持运行该 Python 脚本；关闭后自动回退到方式二（Token）。重新启动命令：`"D:/AI4E-2026-workspace/envs/png2svg/Scripts/python.exe" "D:/AI4E-2026-workspace/contest-hub-upload/png2svg-preview/tools/contest_hub_upload_api.py"`。
- 浏览器私有网络策略阻止公网 HTTPS 页直连 127.0.0.1，因此「在原预览页点按钮直接触发本机 API」在本机 Edge 上**未通过**（已改为打开本机页面上传）。
- **【仍未验证】ChatGPT 实际读取图片**：公开地址已确认匿名 200 且内容正确，但未在 ChatGPT 会话中实际发起读取。
