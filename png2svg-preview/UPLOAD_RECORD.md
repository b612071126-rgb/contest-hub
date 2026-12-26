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
- **上传需使用者本人授权**：由于 GitHub Pages 只读且不允许匿名写入，用户首次上传前需自行创建仅授权 `contest-hub`、仅 `Contents: Read and write` 的细粒度 Token 并粘贴到页面。Token 不会进入仓库源码或聊天记录；如不希望使用个人 Token，只能引入外部后端（本任务明确禁止）。
- **Git 历史体积**：虽然目录只保留一张 `latest.png`，每次覆盖仍会在 Git 历史中留下 blob，长期高频上传会使仓库体积增长。
- **Pages 部署延迟**：提交通常数十秒内生效；若超时，页面会明确提示「提交成功但 Pages 尚未生效」，不会假报成功。

## 8. 如何使用

1. 打开 `https://b612071126-rgb.github.io/contest-hub/png2svg-preview/`
2. 点击页面中的「仅针对 contest-hub 的细粒度 Token」链接，Repository access 仅选 `contest-hub`，Permissions 仅选 `Contents: Read and write`，生成并复制 Token。
3. 在页面选择 PNG / JPG / JPEG / WebP（≤10 MB），粘贴 Token，点击「上传并显示」。
4. 成功后页面显示最新图片与 commit 链接；复制稳定公开地址 `https://b612071126-rgb.github.io/contest-hub/png2svg-preview/uploads/latest.png` 即可给外部读者（含 ChatGPT）访问。
