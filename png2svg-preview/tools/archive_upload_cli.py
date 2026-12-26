"""CLI for baseline migration, archive uploads and integrity verification.

Examples:
  python archive_upload_cli.py --archive-baseline
  python archive_upload_cli.py --upload-file test.png --branch test/archive-002
  python archive_upload_cli.py --verify --branch main
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone

from archive_upload_core import (
    DEFAULT_BRANCH,
    LATEST_PATH,
    MANIFEST_PATH,
    UPLOAD_DIR,
    archive_upload,
    get_token,
    gh_request,
    read_remote_png,
    _ref_state,
    _read_manifest,
)

EXPECTED_BASELINE_SHA256 = "e7001884b898bb74f3a98eca6e47c9597db14fdc58d2f30f5934dc2df2e6dca8"
EXPECTED_BASELINE_COMMIT = "e9ad86a984af7d14c30cc51eaf9975e43583020f"


def cmd_baseline(token):
    latest = read_remote_png(LATEST_PATH, DEFAULT_BRANCH, token)
    actual = hashlib.sha256(latest).hexdigest()
    if actual != EXPECTED_BASELINE_SHA256:
        raise RuntimeError("当前 main/latest.png 与已确认的真实图片 SHA256 不一致，拒绝归档：%s" % actual)
    print("baseline verified: %d bytes, sha256=%s" % (len(latest), actual), flush=True)
    res = archive_upload(
        latest,
        "latest.png",
        branch=DEFAULT_BRANCH,
        token=token,
        uploaded_at="2026-12-26T13:17:28Z",
        source_commit_sha=EXPECTED_BASELINE_COMMIT,
        message="archive(png2svg-preview): preserve existing real latest.png as 001",
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return res


def cmd_verify(branch, token):
    head, tree_sha, entries = _ref_state(branch, token)
    manifest, _ = _read_manifest(entries, token)
    latest = read_remote_png(LATEST_PATH, branch, token)
    latest_sha = hashlib.sha256(latest).hexdigest()
    images = manifest.get("images", [])
    ids = [str(r.get("id")) for r in images]
    ok = True
    checks = []
    for r in images:
        path = UPLOAD_DIR + "/" + str(r["filename"])
        exists = path in entries
        data = read_remote_png(path, branch, token) if exists else b""
        sha = hashlib.sha256(data).hexdigest()
        match = exists and sha == r.get("sha256") and len(data) == r.get("size")
        checks.append({"id": r["id"], "filename": r["filename"], "exists": exists,
                       "sha256": sha, "manifest_sha256": r.get("sha256"), "match": match,
                       "commit_sha": r.get("commit_sha")})
        ok = ok and match
    last_id = manifest.get("latest_id")
    last_rec = next((r for r in images if str(r.get("id")) == str(last_id)), None)
    latest_match = bool(last_rec and last_rec.get("sha256") == latest_sha)
    unique = len(ids) == len(set(ids))
    continuous = ids == ["%03d" % i for i in range(1, len(ids) + 1)]
    ok = ok and latest_match and unique and continuous
    print(json.dumps({
        "ok": ok,
        "branch": branch,
        "head": head,
        "latest_sha256": latest_sha,
        "latest_matches_manifest": latest_match,
        "latest_id": last_id,
        "count": len(images),
        "ids_unique": unique,
        "ids_continuous": continuous,
        "images": checks,
    }, ensure_ascii=False, indent=2))
    return 0 if ok else 1


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--archive-baseline", action="store_true")
    p.add_argument("--upload-file")
    p.add_argument("--branch", default=DEFAULT_BRANCH)
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    token = get_token()
    if args.archive_baseline:
        cmd_baseline(token)
    elif args.upload_file:
        with open(args.upload_file, "rb") as f:
            raw = f.read()
        res = archive_upload(raw, args.upload_file.rsplit("/", 1)[-1], branch=args.branch, token=token)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.verify:
        sys.exit(cmd_verify(args.branch, token))
    else:
        p.error("请指定 --archive-baseline / --upload-file / --verify")


if __name__ == "__main__":
    main()
