const MAX_BYTES = 20 * 1024 * 1024;
const ALLOWED = new Set(["image/png", "image/jpeg", "image/webp"]);

function cors(origin) {
  const allowed = "https://b612071126-rgb.github.io";
  return {
    "Access-Control-Allow-Origin": origin === allowed ? allowed : allowed,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin"
  };
}

function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", ...headers }
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const headers = cors(request.headers.get("Origin"));

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers });
    }

    if (url.pathname === "/api/health" && request.method === "GET") {
      return json({ ok: true, service: "png2svg-image-api" }, 200, headers);
    }

    if (url.pathname === "/api/current" && request.method === "GET") {
      const object = await env.IMAGES.get("current-image");
      if (!object) return json({ ok: false, message: "还没有上传图片" }, 404, headers);
      const responseHeaders = new Headers(headers);
      responseHeaders.set("Content-Type", object.httpMetadata?.contentType || "application/octet-stream");
      responseHeaders.set("Cache-Control", "no-store, max-age=0");
      responseHeaders.set("Content-Disposition", 'inline; filename="latest-upload"');
      responseHeaders.set("X-Image-Uploaded-At", object.customMetadata?.uploadedAt || "");
      return new Response(object.body, { headers: responseHeaders });
    }

    if (url.pathname === "/api/upload" && request.method === "POST") {
      const declaredLength = Number(request.headers.get("Content-Length") || 0);
      if (declaredLength > MAX_BYTES + 1024 * 1024) {
        return json({ ok: false, message: "图片超过 20 MB 限制" }, 413, headers);
      }
      let form;
      try { form = await request.formData(); }
      catch { return json({ ok: false, message: "无法读取上传内容" }, 400, headers); }
      const file = form.get("file");
      if (!(file instanceof File)) return json({ ok: false, message: "没有收到图片文件" }, 400, headers);
      if (!ALLOWED.has(file.type)) return json({ ok: false, message: "只支持 PNG、JPG、WebP" }, 415, headers);
      if (file.size === 0 || file.size > MAX_BYTES) return json({ ok: false, message: "图片为空或超过 20 MB" }, 413, headers);

      const uploadedAt = new Date().toISOString();
      await env.IMAGES.put("current-image", file.stream(), {
        httpMetadata: { contentType: file.type, cacheControl: "no-store" },
        customMetadata: {
          uploadedAt,
          originalName: (file.name || "upload").replace(/[\\r\\n"]/g, "_").slice(0, 120)
        }
      });
      return json({ ok: true, uploadedAt, size: file.size, type: file.type }, 201, headers);
    }

    return json({ ok: false, message: "Not found" }, 404, headers);
  }
};