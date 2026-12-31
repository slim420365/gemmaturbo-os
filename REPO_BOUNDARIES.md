# Gemma Suite & GemmaTurbo OS — Repository Boundaries

| Responsibility | `slim420365/gemma-suite` (App & Suite) | `slim420365/gemmaturbo-os` (ARM64 OS & Node) |
| --- | --- | --- |
| Primary Artifact | `gemma-studio-v12.3.4.zip`, `gemma-bench-v5.1.1.zip`, Master Pack | `gemmaturbo-os-v4.3.4-arm64.zip`, `gemma-node-overlay-v12.3.4.tar.gz` |
| Hardware Specificity | **OS-neutral** (`app/` must contain zero hardcoded handheld names) | Device profiles live strictly under `mesh-node/arm64-os/` |
| Versioning | Suite SemVer (`v12.3.4`) | OS image SemVer (`v4.3.4`) + overlay matched to Suite (`v12.3.4`) |
| Shared Mirror | `mesh-node/` (mirrored byte-for-byte for single-ZIP installs) | `mesh-node/` (**canonical source** for node & ARM64 OS scripts) |
| Release Manifests | `gemma-suite-release.json`, `update-manifest.json` | GitHub Release `v4.3.4` assets (overlay refreshed on Suite bumps) |
