# Actions Artifact and Run-Ledger Policy

Last reviewed: 2026-12-29

## Artifact retention

| Output class | Retention | Long-term record |
|---|---:|---|
| GitHub Pages deployment package | GitHub-managed, currently about 1 day | The deployed site is the durable output |
| Routine structural smoke test | 7 days | No long-term archive unless it establishes a milestone |
| Parameter/threshold sweep | 7 days | Promote selected evidence to a Release when useful |
| Geometry unit tests and canonical reconstruction | 30 days | Completed runs are archived to a verified GitHub Release |
| Ordered OpenCV + five-anchor experiment | 30 days | Completed runs are archived to a verified GitHub Release |

The workflow artifact is a short-lived transfer and inspection copy. The Release is the long-term experiment archive. The Git repository stores source, documentation, compact run metadata, and selected durable evidence—not every temporary output.

## Lifecycle records

The public lifecycle monitor preserves all three events:

- `requested`: queued
- `in_progress`: running
- `completed`: finished, with conclusion and archive status

The live ledger is written to the `ai4e-run-ledger` branch, not `main`. This avoids triggering a GitHub Pages deployment for every lifecycle event while retaining the real-time event records. Completed runs retain a summary JSON and a SHA-256-verified Release archive.

## Storage discipline

- Do not upload private benchmark datasets, credentials, or unrelated files as artifacts.
- Keep routine outputs short-lived.
- Archive only completed, useful experiment evidence.
- Do not delete unexpired historical artifacts merely to optimize a currently small footprint; let the configured retention policy expire them unless a specific cleanup is needed.
