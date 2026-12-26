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

## Upload an image (archive + latest + auto index)

Each upload writes three things in one main commit via the GitHub Git Data API:
1. a permanent numbered file `png2svg-preview/uploads/NNN.png` (never overwrites history),
2. the fixed latest image `png2svg-preview/uploads/latest.png` (same SHA256 as `NNN.png`),
3. an appended record in `png2svg-preview/uploads/manifest.json` (`id`, `filename`, `uploaded_at`, `sha256`, `size`, `mime_type`, `raw_url`, `pages_url`, `commit_sha`).

Permanent Raw URL example for the current real image `001.png`:
`https://raw.githubusercontent.com/b612071126-rgb/contest-hub/main/png2svg-preview/uploads/001.png`
Fixed latest Pages URL:
`https://b612071126-rgb.github.io/contest-hub/png2svg-preview/uploads/latest.png`

The page displays the latest image, its id, the history list with SHA256 and Raw links, and preserves the original experiment index and three-stage preview. GitHub Pages is read-only, so the uploader must paste their own fine-grained token (single repository `contest-hub`, `Contents: Read and write` only) in the page, or use the local `127.0.0.1` API. The token is never written to HTML, JavaScript, repository files, or browser storage. See [UPLOAD_RECORD.md](UPLOAD_RECORD.md) section 10 for design, commits, Pages builds and verification evidence.
