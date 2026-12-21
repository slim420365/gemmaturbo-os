# Hotfix Release Notes Workflow (Suggestion #10)

For small patches and hotfixes (e.g., `v8.5.1`), **skip regenerating** the full Owner's Manual and Setup Guide unless a user-facing workflow actually changes.

1. Bump `VERSION` and run `python3 smoke_check_v2.py <studio.zip> <bench.zip>`.
2. Regenerate **only** the 1-page `Release-Notes.pdf` (bullet list of fixes + SHA-256 checksums).
3. Update `update-manifest.json` + `.sha256` sidecars and upload to GitHub Releases.
