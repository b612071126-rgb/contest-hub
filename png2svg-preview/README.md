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
