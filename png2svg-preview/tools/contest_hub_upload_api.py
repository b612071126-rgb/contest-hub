"""Local-only upload API for the contest-hub PNG2SVG preview page.

Binds strictly to 127.0.0.1. Reads the GitHub credential from the local `gh`
session in memory per request; never writes it to disk, source, or responses.
Each upload atomically creates a permanent NNN.png archive, updates latest.png
and appends to uploads/manifest.json (using archive_upload_core).
"""
import base64
import json
import re
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from archive_upload_core import (
    BRANCH_RE,
    DEFAULT_BRANCH,
    MANIFEST_PATH,
    OWNER,
    REPO,
    UPLOAD_DIR,
    archive_upload,
)

HOST, PORT = "127.0.0.1", 8765
ALLOWED_ORIGINS = {
    "https://b612071126-rgb.github.io",
    "http://127.0.0.1:8765",
    "http://localhost:8765",
}


def resolve_branch(requested):
    branch = str(requested or DEFAULT_BRANCH).strip()
    if not BRANCH_RE.match(branch):
        raise ValueError("分支名不合法。")
    # Public/local page may only write main; isolated test branches must be explicit test/* names.
    if branch != DEFAULT_BRANCH and not branch.startswith("test/"):
        raise ValueError("仅允许写入 main 或 test/* 独立测试分支。")
    return branch


LOCAL_PAGE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>contest-hub 本地归档上传 API</title>
<style>body{font-family:system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 20px;color:#1f2937}
.box{border:1px solid #d0d5dd;padding:20px;border-radius:10px}button{padding:8px 16px}pre{white-space:pre-wrap;word-break:break-all}
input{width:100%;padding:8px;box-sizing:border-box}code{background:#f3f4f6;padding:2px 4px;border-radius:4px}</style>
<div class="box"><h2>contest-hub 本地归档上传（无需填写 Token）</h2>
<p>仅监听 127.0.0.1，凭证来自本机 gh 会话，不写入任何文件或网页。每次上传生成独立 <code>NNN.png</code> 永久归档、同步覆盖 <code>latest.png</code> 并追加 <code>manifest.json</code>。</p>
<p><label>目标分支（测试请填 <code>test/...</code>，勿动 main）：<input id="br" value="main"></label></p>
<input id="f" type="file" accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp" required>
<p><button id="b" type="button">上传并归档</button></p>
<p id="s"></p><pre id="r"></pre>
<p><a href="https://b612071126-rgb.github.io/contest-hub/png2svg-preview/" target="_blank">打开原 PNG2SVG 预览页</a></p></div>
<script>
const $=i=>document.getElementById(i);
$("b").onclick=async()=>{
 const f=$("f").files[0];if(!f){$("s").textContent="请先选择图片";return}
 $("b").disabled=true;$("s").textContent="正在上传……";$("r").textContent="";
 try{
  const b64=await new Promise((res,rej)=>{const r=new FileReader();r.onload=()=>res(r.result.split(",")[1]);r.onerror=rej;r.readAsDataURL(f)});
  const resp=await fetch("/upload",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({filename:f.name,content_b64:b64,branch:$("br").value.trim()})});
  const d=await resp.json();
  if(!resp.ok||!d.ok)throw Error(d.error||("HTTP "+resp.status));
  $("s").textContent="归档成功："+d.filename+"（"+d.commit_sha.slice(0,12)+"）。正在等待 Pages 部署……";
  const img=new Image();img.onload=()=>{$("s").textContent="已完成："+d.filename+" 已部署";$("r").innerHTML='<img src="'+d.latest_pages_url+'?v='+d.commit_sha+'" style="max-width:100%">\\n'+JSON.stringify(d,null,2)};
  img.onerror=()=>{$("s").textContent="GitHub 提交成功但 Pages 尚未部署，稍后刷新";$("r").textContent=JSON.stringify(d,null,2)};
  img.src=d.latest_pages_url+"?v="+d.commit_sha+"&probe="+Date.now();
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
                "api": "contest-hub-local-archive-upload",
                "repo": OWNER + "/" + REPO,
                "upload_dir": UPLOAD_DIR,
                "latest": UPLOAD_DIR + "/latest.png",
                "manifest": MANIFEST_PATH,
                "branch": DEFAULT_BRANCH,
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
            branch = resolve_branch(body.get("branch"))
            result = archive_upload(raw, filename, branch=branch)
            self.reply(200, result)
        except (ValueError, json.JSONDecodeError) as e:
            self.reply(400, {"ok": False, "error": str(e)})
        except Exception as e:
            self.reply(502, {"ok": False, "error": str(e)})


if __name__ == "__main__":
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"[local-api] listening on http://{HOST}:{PORT} -> {OWNER}/{REPO}:{UPLOAD_DIR} (branch {DEFAULT_BRANCH})", flush=True)
    srv.serve_forever()
