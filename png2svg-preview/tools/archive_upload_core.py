"""Atomic archive + latest + manifest upload core for contest-hub PNG2SVG preview.

Design guarantees:
- One commit (commit 1) updates NNN.png, latest.png and uploads/manifest.json together
  using the GitHub Git Data API with a compare-and-swap ref update (force=false).
- A second, metadata-only commit backfills commit_sha of the newly appended record
  with commit 1's SHA (a commit cannot contain its own SHA).
- Next numeric id is derived from BOTH existing NNN.png tree entries and manifest ids;
  existing archive files are never overwritten; CAS conflict retries recompute the id.
- Manifest is always read from the current branch tree and appended to; never reset.
"""
import base64
import hashlib
import io
import json
import re
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from PIL import Image

OWNER = "b612071126-rgb"
REPO = "contest-hub"
DEFAULT_BRANCH = "main"
UPLOAD_DIR = "png2svg-preview/uploads"
LATEST_PATH = UPLOAD_DIR + "/latest.png"
MANIFEST_PATH = UPLOAD_DIR + "/manifest.json"
API = "https://api.github.com/repos/" + OWNER + "/" + REPO
RAW_BASE = "https://raw.githubusercontent.com/" + OWNER + "/" + REPO
PAGES_BASE = "https://" + OWNER + ".github.io/" + REPO

MAX_BYTES = 10 * 1024 * 1024
MAX_PNG_BYTES = 20 * 1024 * 1024
ALLOWED_EXT = (".png", ".jpg", ".jpeg", ".webp")
ID_RE = re.compile(r"^(\d{3,})\.png$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9._/\-]+$")


def get_token():
    token = subprocess.check_output(["gh", "auth", "token"], text=True, timeout=20).strip()
    if not token:
        raise RuntimeError("本机 gh 会话未找到可用凭证，请先运行 gh auth login。")
    return token


def gh_request(path, method="GET", token=None, body=None, retries=8):
    """Request GitHub API with retry on transient transport / 5xx errors."""
    url = API + path if path.startswith("/") else path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "contest-hub-archive-upload",
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    if data is not None:
        headers["Content-Type"] = "application/json"
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                payload = resp.read()
                return json.loads(payload.decode("utf-8")) if payload else {}
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(raw)
            except Exception:
                parsed = {"message": raw[:300]}
            msg = parsed.get("message", str(parsed))[:300]
            err = RuntimeError("GitHub %s %s: %s" % (method, e.code, msg))
            err.status = e.code
            if e.code in (409, 422, 400, 401, 403, 404):
                raise err
            last = err
        except Exception as e:
            last = RuntimeError("GitHub %s 传输失败: %s" % (method, str(e)[:200]))
        time.sleep(1.0 + 0.5 * attempt)
    raise last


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


def _ref_state(branch, token):
    ref = gh_request("/git/ref/heads/" + branch, "GET", token)
    head = ref["object"]["sha"]
    commit = gh_request("/git/commits/" + head, "GET", token)
    tree_sha = commit["tree"]["sha"]
    tree = gh_request("/git/trees/" + tree_sha + "?recursive=1", "GET", token)
    entries = {item["path"]: item for item in tree.get("tree", []) if item.get("type") == "blob"}
    return head, tree_sha, entries


def _read_manifest(entries, token):
    item = entries.get(MANIFEST_PATH)
    if not item:
        return {"version": 1, "latest_id": None, "images": []}, False
    blob = gh_request("/git/blobs/" + item["sha"], "GET", token)
    content = blob.get("content", "")
    if blob.get("encoding") != "base64":
        raise RuntimeError("manifest.json blob 编码不是 base64，拒绝解析。")
    data = json.loads(base64.b64decode(content).decode("utf-8"))
    if data.get("version") != 1 or not isinstance(data.get("images"), list):
        raise RuntimeError("manifest.json 结构不符合 version=1 约定，拒绝覆盖。")
    return data, True


def _used_ids(entries, manifest):
    used = set()
    for path in entries:
        if path.startswith(UPLOAD_DIR + "/"):
            m = ID_RE.match(path.rsplit("/", 1)[-1])
            if m:
                used.add(int(m.group(1)))
    for rec in manifest.get("images", []):
        m = ID_RE.match(str(rec.get("filename", "")))
        if m:
            used.add(int(m.group(1)))
        m2 = re.fullmatch(r"\d{3,}", str(rec.get("id", "")))
        if m2:
            used.add(int(m2.group(0)))
    return used


def git_blob_sha1(content):
    return hashlib.sha1(b"blob " + str(len(content)).encode("ascii") + b"\x00" + content).hexdigest()


def _create_blob(content_bytes, token):
    res = gh_request("/git/blobs", "POST", token, {
        "content": base64.b64encode(content_bytes).decode("ascii"),
        "encoding": "base64",
    })
    return res["sha"]


def _atomic_commit(message, file_map, head, base_tree, token, branch):
    """Create blobs, tree, commit and CAS-update ref in a single logical operation."""
    tree_entries = []
    for path, content_bytes in file_map.items():
        if isinstance(content_bytes, str) and content_bytes.startswith("blob:"):
            blob_sha = content_bytes[5:]
        else:
            blob_sha = _create_blob(content_bytes, token)
        tree_entries.append({"path": path, "mode": "100644", "type": "blob", "sha": blob_sha})
    new_tree = gh_request("/git/trees", "POST", token, {"base_tree": base_tree, "tree": tree_entries})
    new_commit = gh_request("/git/commits", "POST", token, {
        "message": message,
        "tree": new_tree["sha"],
        "parents": [head],
    })
    commit_sha = new_commit["sha"]
    try:
        gh_request("/git/refs/heads/" + branch, "PATCH", token, {"sha": commit_sha, "force": False})
    except RuntimeError as e:
        if getattr(e, "status", None) in (409, 422):
            return None, commit_sha
        raise
    return commit_sha, commit_sha


def _repair_missing_commit_sha(manifest, entries, branch, token):
    """Backfill commit_sha for records created by interrupted uploads (best effort)."""
    changed = False
    for rec in manifest.get("images", []):
        if rec.get("commit_sha"):
            continue
        name = str(rec.get("filename", ""))
        path = UPLOAD_DIR + "/" + name
        if path not in entries:
            continue
        commits = gh_request("/commits?path=" + path + "&sha=" + branch + "&per_page=1", "GET", token)
        if commits and commits[0].get("sha"):
            rec["commit_sha"] = commits[0]["sha"]
            changed = True
    return changed


def archive_upload(png_bytes, filename="upload.png", *, branch=DEFAULT_BRANCH,
                   token=None, uploaded_at=None, source_commit_sha=None,
                   message=None, max_conflicts=8):
    """Archive png_bytes as next NNN.png, update latest.png and manifest.json atomically.

    Returns metadata dict including id, filename, sha256, size, mime_type,
    raw_url, pages_url, commit_sha and manifest_commit_sha.
    """
    if not BRANCH_RE.match(branch):
        raise ValueError("分支名不合法。")
    png_bytes, converted = prepare_png(png_bytes, filename)
    sha256 = hashlib.sha256(png_bytes).hexdigest()
    mime_type = detect_magic(png_bytes)
    uploaded_at = uploaded_at or datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    token = token or get_token()
    msg = message or ("chore(png2svg-preview): archive %s and update latest" % UPLOAD_DIR)

    for conflict in range(max_conflicts):
        head, tree_sha, entries = _ref_state(branch, token)
        manifest, manifest_exists = _read_manifest(entries, token)
        if _repair_missing_commit_sha(manifest, entries, branch, token):
            # Persist repaired manifest before appending new record.
            repaired = _atomic_commit(
                "chore(png2svg-preview): repair manifest commit_sha",
                {MANIFEST_PATH: (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")},
                head, tree_sha, token, branch,
            )
            if repaired[0] is None:
                continue
            head, tree_sha, entries = _ref_state(branch, token)
            manifest, manifest_exists = _read_manifest(entries, token)

        used = _used_ids(entries, manifest)
        new_id = "%03d" % (max(used, default=0) + 1)
        new_filename = new_id + ".png"
        new_path = UPLOAD_DIR + "/" + new_filename
        if new_path in entries:
            # Never overwrite an existing archive file.
            continue

        record = {
            "id": new_id,
            "filename": new_filename,
            "uploaded_at": uploaded_at,
            "sha256": sha256,
            "size": len(png_bytes),
            "mime_type": mime_type,
            "raw_url": RAW_BASE + "/" + branch + "/" + new_path,
            "pages_url": PAGES_BASE + "/" + new_path,
            "commit_sha": "",
        }
        if source_commit_sha:
            record["source_commit_sha"] = source_commit_sha
        new_manifest = {
            "version": 1,
            "latest_id": new_id,
            "images": list(manifest.get("images", [])) + [record],
        }
        manifest_bytes = (json.dumps(new_manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        # Reuse an existing git blob when byte-identical content is already in the tree
        # (e.g. archiving existing latest.png). Avoids re-uploading large payloads.
        existing_git_sha = git_blob_sha1(png_bytes)
        png_payload = ("blob:" + existing_git_sha
                       if any(item.get("sha") == existing_git_sha for item in entries.values())
                       else png_bytes)
        commit_sha, _ = _atomic_commit(
            msg,
            {new_path: png_payload, LATEST_PATH: png_payload, MANIFEST_PATH: manifest_bytes},
            head, tree_sha, token, branch,
        )
        if commit_sha is None:
            continue

        # Backfill commit_sha (metadata-only second commit); CAS-retry under concurrency.
        for backfill in range(max_conflicts):
            head2, tree2, entries2 = _ref_state(branch, token)
            m2, _ = _read_manifest(entries2, token)
            target = next((r for r in m2.get("images", []) if r.get("id") == new_id
                           and r.get("filename") == new_filename and r.get("sha256") == sha256), None)
            if target is None:
                raise RuntimeError("回填失败：manifest 中找不到刚追加的记录，可能已被并发修改。")
            if target.get("commit_sha") == commit_sha:
                manifest_commit_sha = head2
                break
            target["commit_sha"] = commit_sha
            m2["latest_id"] = new_id
            filled_bytes = (json.dumps(m2, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            res_sha, _ = _atomic_commit(
                "chore(png2svg-preview): backfill commit_sha for " + new_filename,
                {MANIFEST_PATH: filled_bytes},
                head2, tree2, token, branch,
            )
            if res_sha is not None:
                manifest_commit_sha = res_sha
                break
        else:
            raise RuntimeError("回填 commit_sha 连续冲突，请重试。")

        return {
            "ok": True,
            "id": new_id,
            "filename": new_filename,
            "uploaded_at": uploaded_at,
            "sha256": sha256,
            "size": len(png_bytes),
            "mime_type": mime_type,
            "raw_url": record["raw_url"],
            "pages_url": record["pages_url"],
            "latest_raw_url": RAW_BASE + "/" + branch + "/" + LATEST_PATH,
            "latest_pages_url": PAGES_BASE + "/" + LATEST_PATH,
            "commit_sha": commit_sha,
            "manifest_commit_sha": manifest_commit_sha,
            "commit_url": "https://github.com/" + OWNER + "/" + REPO + "/commit/" + commit_sha,
            "branch": branch,
            "converted": converted,
        }
    raise RuntimeError("并发冲突次数过多，未生成新编号；现有归档未被覆盖。")


def read_remote_png(path, branch=DEFAULT_BRANCH, token=None):
    """Read raw file bytes by Git Data API blob (authoritative, no CDN cache)."""
    token = token or get_token()
    head, _, entries = _ref_state(branch, token)
    if path not in entries:
        raise RuntimeError("路径不存在: " + path)
    blob = gh_request("/git/blobs/" + entries[path]["sha"], "GET", token)
    return base64.b64decode(blob["content"])
