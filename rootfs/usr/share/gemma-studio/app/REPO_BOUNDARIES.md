# Gemma Suite & GemmaTurbo OS — Repository Boundaries

To keep releases clean, auditable, and independently maintainable, the project is split across **two public repositories**:

| Responsibility | `slim420365/gemma-suite` (App & Suite) | `slim420365/gemmaturbo-os` (ARM64 OS & Node) |
| --- | --- | --- |
| Primary Artifact | `gemma-studio-v12.3.4.zip`, `gemma-bench-v5.1.1.zip`, Master Pack | `gemmaturbo-os-v2.7.0-arm64.zip`, `gemma-node-overlay-v12.3.4.tar.gz` |
| Hardware Specificity | **OS-neutral** (`app/` must contain zero hardcoded handheld names) | Device profiles live strictly under `mesh-node/arm64-os/` |
| Versioning | Suite SemVer (`v12.3.4`) | OS image SemVer (`v2.7.0`) + overlay matched to Suite (`v12.3.4`) |
| Shared Mirror | `mesh-node/` (mirrored byte-for-byte for single-ZIP installs) | `mesh-node/` (**canonical source** for node & ARM64 OS scripts) |
| Release Manifests | `gemma-suite-release.json`, `update-manifest.json` | GitHub Release `v2.7.0` assets (overlay refreshed on Suite bumps) |

## Rules for Keeping Both Repos Clean
1. **Edit hardware/console OS files only in `gemmaturbo-os` (`mesh-node/arm64-os/`)**, then mirror `mesh-node/` into `gemma-studio` and rebuild the overlay tarball.
2. **Keep `app/` completely hardware-neutral** so Gemma Studio stays portable across Windows, macOS, Linux, and ARM64 devices.
3. **Single runtime config on ARM64 handhelds:** `~/.config/gemma-thor/config.json` (managed by `thor-config.py`, auto-migrating legacy split files).
4. **Verify before publishing:** run `06_Verify_Repo_Boundaries.py` to confirm `mesh-node/` triple parity and zero cross-repo leakage.
