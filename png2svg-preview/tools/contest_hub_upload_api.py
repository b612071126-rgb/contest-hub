"""Local-only upload API for the contest-hub PNG2SVG preview page.

Binds strictly to 127.0.0.1. Reads the GitHub credential from the local `gh`
session in memory per request; never writes it to disk, source, or responses.
Writes only to png2svg-preview/uploads/latest.png on main.
"""
import base64
import hashlib
import io
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PIL import Image

OWNER = "b612071126-rgb"
REPO = "contest-hub"
BRANCH = "main"
UPLOAD_PATH = "png2svg-preview/uploads/latest.png"
API_URL = f"https://api.github.com/repos/{OWNER}/{REPO}/contents/{UPLOAD_PATH}"
PUBLIC_URL = f"https://{OWNER}.github.io/{REPO}/{UPLOAD_PATH}"
HOST, PORT = "127.0.0.1", 8765
MAX_BYTES = 10 * 1024 * 1024
MAX_PNG_BYTES = 20 * 1024 * 1024
ALLOWED_EXT = (".png", ".jpg", ".jpeg", ".webp")
ALLOWED_ORIGINS = {
    "https://b612071126-rgb.github.io",
    "http://127.0.0.1:8765",
    "http://localhost:8765",
}


def get_token():
    token = subprocess.check_output(["gh", "auth", "token"], text=True, timeout=20).strip()
    if not token:
        raise RuntimeError("本机 gh 会话未找到可用凭证，请先运行 gh auth login。")
    return token


def github_request(url, method, token, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Authorization": "Bearer " + token,
        "User-Agent": "contest-hub-local-upload",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"message": raw[:300]}
        raise RuntimeError(f"GitHub {method} {e.code}: {parsed.get('message', str(parsed))[:300]}")


def detect_magic(b):
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(b) >= 3 and b[0] == 0xFF and b[1] == 0xD8 and b[2] == 0xFF:
        return "image/jpeg"
    if len(b) >= 12 and b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "image/webp"
    return None


def prepare_png(raw, filename):
    if not filename.lower().endswith(ALLOWED_EXT):
        raise ValueError("只接受 PNG / JPG / JPEG / WebP 文件。")
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("图片为空或超过 10 MB。")
    magic = detect_magic(raw)
    if not magic:
        raise ValueError("文件内容不是有效的 PNG / JPEG / WebP 图片。")
    if magic == "image/png":
        if len(raw) > MAX_PNG_BYTES:
            raise ValueError("PNG 超过 20 MB。")
        return raw, False
    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        buf = io.BytesIO()
        im.convert("RGBA" if "A" in im.getbands() else "RGB").save(buf, format="PNG")
        out = buf.getvalue()
    if len(out) > MAX_PNG_BYTES:
        raise ValueError("转换为 PNG 后超过 20 MB，请压缩原图。")
    return out, True


def upload_image(raw, filename):
    png_bytes, converted = prepare_png(raw, filename)
    token = get_token()
    status, current = github_request(API_URL, "GET", token)
    sha = current.get("sha") if isinstance(current, dict) else None
    body = {
        "message": "chore(png2svg-preview): update latest uploaded image",
        "content": base64.b64encode(png_bytes).decode("ascii"),
        "branch": BRANCH,
    }
    if sha:
        body["sha"] = sha
    status, res = github_request(API_URL, "PUT", token, body)
    commit = (res.get("commit") or {}) if isinstance(res, dict) else {}
    commit_sha = commit.get("sha", "")
    if not commit_sha:
        raise RuntimeError("GitHub 返回成功但未包含 commit SHA，不能视为上传成功。")
    return {
        "ok": True,
        "commit_sha": commit_sha,
        "commit_url": commit.get("html_url", ""),
        "public_url": PUBLIC_URL,
        "image_url": PUBLIC_URL + "?v=" + commit_sha,
        "bytes": len(png_bytes),
        "converted": converted,
        "source_sha256": hashlib.sha256(png_bytes).hexdigest(),
    }


LOCAL_PAGE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><title>contest-hub 本地上传 API</title>
<style>body{font-family:system-ui,sans-serif;max-width:720px;margin:40px auto;padding:0 20px;color:#1f2937}
.box{border:1px solid #d0d5dd;padding:20px;border-radius:10px}button{padding:8px 16px}pre{white-space:pre-wrap;word-break:break-all}</style>
<div class="box"><h2>contest-hub 本地上传（无需填写 Token）</h2>
<p>仅监听 127.0.0.1，凭证来自本机 gh 会话，不写入任何文件或网页。每次覆盖 png2svg-preview/uploads/latest.png。</p>
<input id="f" type="file" accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp" required>
<button id="b" type="button">上传并显示</button>
<p id="s"></p><pre id="r"></pre>
<p><a href="https://b612071126-rgb.github.io/contest-hub/png2svg-preview/" target="_blank">打开原 PNG2SVG 预览页</a></p></div>
<script>
const $=i=>document.getElementById(i);
$("b").onclick=async()=>{
 const f=$("f").files[0];if(!f){$("s").textContent="请先选择图片";return}
 $("b").disabled=true;$("s").textContent="正在上传……";$("r").textContent="";
 try{
  const b64=await new Promise((res,rej)=>{const r=new FileReader();r.onload=()=>res(r.result.split(",")[1]);r.onerror=rej;r.readAsDataURL(f)});
  const resp=await fetch("/upload",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({filename:f.name,content_b64:b64})});
  const d=await resp.json();
  if(!resp.ok||!d.ok)throw Error(d.error||("HTTP "+resp.status));
  $("s").textContent="提交成功："+d.commit_sha.slice(0,12)+"。正在等待 Pages 部署……";
  const img=new Image();img.onload=()=>{$("s").textContent="已完成："+d.commit_sha.slice(0,12)+" 已部署";$("r").innerHTML='<img src="'+d.image_url+'" style="max-width:100%">\\n'+d.image_url};
  img.onerror=()=>{$("s").textContent="GitHub 提交成功但 Pages 尚未部署，稍后刷新";$("r").textContent=d.image_url};
  img.src=d.image_url+"&probe="+Date.now();
 }catch(e){$("s").textContent="上传失败："+e.message}
 finally{$("b").disabled=false}
};
</script></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("[local-api] " + (fmt % args) + "\n")

    def cors(self):
        origin = self.headers.get("Origin", "")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")

    def reply(self, code, obj):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.cors()
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.end_headers()

    def do_GET(self):
        if self.path.startswith("/health"):
            self.reply(200, {
                "ok": True,
                "api": "contest-hub-local-upload",
                "repo": OWNER + "/" + REPO,
                "target": UPLOAD_PATH,
                "public_url": PUBLIC_URL,
            })
        elif self.path in ("/", "/index.html"):
            raw = LOCAL_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        else:
            self.reply(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path != "/upload":
            self.reply(404, {"ok": False, "error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 16 * 1024 * 1024:
                raise ValueError("请求体为空或超过 16 MB（base64 上限）。")
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            filename = str(body.get("filename", ""))
            content_b64 = str(body.get("content_b64", ""))
            if not re.fullmatch(r"[A-Za-z0-9+/]*={0,2}", content_b64):
                raise ValueError("content_b64 不是合法 base64。")
            raw = base64.b64decode(content_b64, validate=True)
            result = upload_image(raw, filename)
            self.reply(200, result)
        except (ValueError, json.JSONDecodeError) as e:
            self.reply(400, {"ok": False, "error": str(e)})
        except Exception as e:
            self.reply(502, {"ok": False, "error": str(e)})


if __name__ == "__main__":
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"[local-api] listening on http://{HOST}:{PORT} -> {OWNER}/{REPO}:{UPLOAD_PATH}", flush=True)
    srv.serve_forever()
