/* Browser/Node upload core for contest-hub PNG2SVG archive + latest + manifest.
 * Uses the same Git Data API compare-and-swap algorithm as tools/archive_upload_core.py.
 * No token is stored; token is passed per call and exists only in memory.
 */
(function (root) {
  "use strict";
  const OWNER = "b612071126-rgb";
  const REPO = "contest-hub";
  const DEFAULT_BRANCH = "main";
  const UPLOAD_DIR = "png2svg-preview/uploads";
  const LATEST_PATH = UPLOAD_DIR + "/latest.png";
  const MANIFEST_PATH = UPLOAD_DIR + "/manifest.json";
  const API = "https://api.github.com/repos/" + OWNER + "/" + REPO;
  const RAW_BASE = "https://raw.githubusercontent.com/" + OWNER + "/" + REPO;
  const PAGES_BASE = "https://" + OWNER + ".github.io/" + REPO;
  const ID_RE = /^(\d{3,})\.png$/;

  function bytesToBase64(bytes) {
    const chunk = 0x8000;
    let out = "";
    for (let i = 0; i < bytes.length; i += chunk) {
      out += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
    }
    return btoa(out);
  }

  function base64ToBytes(b64) {
    const bin = atob(b64);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }

  function base64ToText(b64) {
    return new TextDecoder("utf-8").decode(base64ToBytes(b64));
  }

  async function sha256Hex(bytes) {
    if (!globalThis.crypto || !globalThis.crypto.subtle) {
      throw Error("当前环境不支持 Web Crypto SHA-256（需 HTTPS 或 localhost 安全上下文）。");
    }
    const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(digest)).map(b => b.toString(16).padStart(2, "0")).join("");
  }

  function apiError(res, data) {
    const msg = (data && data.message) ? String(data.message) : "HTTP " + res.status;
    if (res.status === 401) return "GitHub 授权失败（401）：Token 无效或已过期。";
    if (res.status === 403) return "GitHub 拒绝写入（403）：" + (/rate limit/i.test(msg) ? "API 速率超限，请稍后重试。" : "请确认细粒度 Token 仅授权 contest-hub 且 Contents 为 Read and write；" + msg);
    if (res.status === 404) return "目标仓库或路径不可写（404）：" + msg;
    return "GitHub 请求失败（" + res.status + "）：" + msg;
  }

  const sleep = ms => new Promise(r => setTimeout(r, ms));

  async function gh(path, method, token, body, retries) {
    const max = retries === undefined ? 6 : retries;
    let last;
    for (let i = 0; i < max; i++) {
      const headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Authorization": "Bearer " + token,
      };
      if (body !== undefined) headers["Content-Type"] = "application/json";
      let res, data;
      try {
        res = await fetch(API + path, {
          method,
          headers,
          body: body === undefined ? undefined : JSON.stringify(body),
          cache: "no-store",
        });
        try { data = await res.json(); } catch { data = null; }
      } catch (e) {
        last = Error("网络请求失败：" + e.message);
        await sleep(800 + 500 * i);
        continue;
      }
      if (res.ok) return data || {};
      const err = Error(apiError(res, data));
      err.status = res.status;
      if (res.status === 409 || res.status === 422 || res.status === 400 || res.status === 401 || res.status === 403 || res.status === 404) throw err;
      last = err;
      await sleep(800 + 500 * i);
    }
    throw last || Error("GitHub 请求失败");
  }

  async function refState(branch, token) {
    const ref = await gh("/git/ref/heads/" + branch, "GET", token);
    const head = ref.object.sha;
    const commit = await gh("/git/commits/" + head, "GET", token);
    const treeSha = commit.tree.sha;
    const tree = await gh("/git/trees/" + treeSha + "?recursive=1", "GET", token);
    const entries = {};
    for (const item of (tree.tree || [])) if (item.type === "blob") entries[item.path] = item;
    return { head, treeSha, entries };
  }

  async function readManifest(entries, token) {
    const item = entries[MANIFEST_PATH];
    if (!item) return { version: 1, latest_id: null, images: [] };
    const blob = await gh("/git/blobs/" + item.sha, "GET", token);
    if (blob.encoding !== "base64") throw Error("manifest.json blob 编码不是 base64，拒绝解析。");
    const data = JSON.parse(base64ToText(blob.content));
    if (data.version !== 1 || !Array.isArray(data.images)) throw Error("manifest.json 结构不符合 version=1 约定，拒绝覆盖。");
    return data;
  }

  function usedIds(entries, manifest) {
    const used = new Set();
    for (const path of Object.keys(entries)) {
      if (!path.startsWith(UPLOAD_DIR + "/")) continue;
      const m = ID_RE.exec(path.split("/").pop());
      if (m) used.add(parseInt(m[1], 10));
    }
    for (const rec of (manifest.images || [])) {
      const m = ID_RE.exec(String(rec.filename || ""));
      if (m) used.add(parseInt(m[1], 10));
      const m2 = /^\d{3,}$/.exec(String(rec.id || ""));
      if (m2) used.add(parseInt(m2[0], 10));
    }
    return used;
  }

  async function gitBlobSha1(bytes) {
    if (!globalThis.crypto || !globalThis.crypto.subtle) return null;
    const header = new TextEncoder().encode("blob " + bytes.length + "\0");
    const buf = new Uint8Array(header.length + bytes.length);
    buf.set(header); buf.set(bytes, header.length);
    const digest = await globalThis.crypto.subtle.digest("SHA-1", buf);
    return Array.from(new Uint8Array(digest)).map(b => b.toString(16).padStart(2, "0")).join("");
  }

  async function atomicCommit(message, fileMap, head, baseTree, token, branch) {
    const tree = [];
    for (const [path, bytes] of Object.entries(fileMap)) {
      const blobSha = (typeof bytes === "string" && bytes.startsWith("blob:")) ? bytes.slice(5)
        : (await gh("/git/blobs", "POST", token, { content: bytesToBase64(bytes), encoding: "base64" })).sha;
      tree.push({ path, mode: "100644", type: "blob", sha: blobSha });
    }
    const newTree = await gh("/git/trees", "POST", token, { base_tree: baseTree, tree });
    const newCommit = await gh("/git/commits", "POST", token, { message, tree: newTree.sha, parents: [head] });
    const commitSha = newCommit.sha;
    try {
      await gh("/git/refs/heads/" + branch, "PATCH", token, { sha: commitSha, force: false });
      return commitSha;
    } catch (e) {
      if (e.status === 409 || e.status === 422) return null;
      throw e;
    }
  }

  async function uploadWithToken(opts) {
    const token = String(opts.token || "").trim();
    if (!token || !/^[\x21-\x7E]+$/.test(token)) throw Error("Token 为空或含非 ASCII 字符。");
    const branch = String(opts.branch || DEFAULT_BRANCH);
    if (!/^[A-Za-z0-9._/\-]+$/.test(branch)) throw Error("分支名不合法。");
    const bytes = opts.bytes instanceof Uint8Array ? opts.bytes : new Uint8Array(opts.bytes);
    if (bytes.length === 0 || bytes.length > 20 * 1024 * 1024) throw Error("PNG 为空或超过 20 MB。");
    const sha256 = await sha256Hex(bytes);
    const uploadedAt = opts.uploadedAt || new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
    const message = opts.message || ("chore(png2svg-preview): archive " + UPLOAD_DIR);

    for (let conflict = 0; conflict < 8; conflict++) {
      const st = await refState(branch, token);
      const manifest = await readManifest(st.entries, token);
      const ids = usedIds(st.entries, manifest);
      const newId = String(Math.max(0, ...Array.from(ids)) + 1).padStart(3, "0");
      const filename = newId + ".png";
      const newPath = UPLOAD_DIR + "/" + filename;
      if (st.entries[newPath]) continue; // never overwrite an existing archive

      const record = {
        id: newId,
        filename,
        uploaded_at: uploadedAt,
        sha256,
        size: bytes.length,
        mime_type: "image/png",
        raw_url: RAW_BASE + "/" + branch + "/" + newPath,
        pages_url: PAGES_BASE + "/" + newPath,
        commit_sha: "",
      };
      const newManifest = {
        version: 1,
        latest_id: newId,
        images: (manifest.images || []).concat([record]),
      };
      const manifestBytes = new TextEncoder().encode(JSON.stringify(newManifest, null, 2) + "\n");
      const existingSha = await gitBlobSha1(bytes);
      const reused = existingSha && Object.values(st.entries).some(x => x.sha === existingSha);
      const pngPayload = reused ? ("blob:" + existingSha) : bytes;
      const commitSha = await atomicCommit(message, {
        [newPath]: pngPayload,
        [LATEST_PATH]: pngPayload,
        [MANIFEST_PATH]: manifestBytes,
      }, st.head, st.treeSha, token, branch);
      if (!commitSha) continue;

      // Backfill commit_sha of this record in a metadata-only second commit.
      let manifestCommitSha = commitSha;
      for (let bf = 0; bf < 8; bf++) {
        const st2 = await refState(branch, token);
        const m2 = await readManifest(st2.entries, token);
        const target = (m2.images || []).find(r => r.id === newId && r.filename === filename && r.sha256 === sha256);
        if (!target) throw Error("回填失败：manifest 中找不到刚追加的记录。");
        if (target.commit_sha === commitSha) { manifestCommitSha = st2.head; break; }
        target.commit_sha = commitSha;
        m2.latest_id = newId;
        const filled = new TextEncoder().encode(JSON.stringify(m2, null, 2) + "\n");
        const resSha = await atomicCommit(
          "chore(png2svg-preview): backfill commit_sha for " + filename,
          { [MANIFEST_PATH]: filled }, st2.head, st2.treeSha, token, branch
        );
        if (resSha) { manifestCommitSha = resSha; break; }
      }
      return {
        ok: true,
        id: newId,
        filename,
        uploaded_at: uploadedAt,
        sha256,
        size: bytes.length,
        mime_type: "image/png",
        raw_url: record.raw_url,
        pages_url: record.pages_url,
        latest_raw_url: RAW_BASE + "/" + branch + "/" + LATEST_PATH,
        latest_pages_url: PAGES_BASE + "/" + LATEST_PATH,
        commit_sha: commitSha,
        manifest_commit_sha: manifestCommitSha,
        commit_url: "https://github.com/" + OWNER + "/" + REPO + "/commit/" + commitSha,
        branch,
      };
    }
    throw Error("并发冲突次数过多，未生成新编号；现有归档未被覆盖。");
  }

  root.ArchiveUpload = {
    OWNER, REPO, DEFAULT_BRANCH, UPLOAD_DIR, LATEST_PATH, MANIFEST_PATH,
    RAW_BASE, PAGES_BASE,
    bytesToBase64, base64ToBytes, base64ToText, sha256Hex, uploadWithToken,
  };
})(typeof window !== "undefined" ? window : globalThis);
