# GemmaTurbo OS — Device Images & Universal Node Overlay

Companion repository for **Gemma Suite** (`https://github.com/slim420365/gemma-suite`). Kept separate so device `.img.xz` releases never interfere with Gemma Studio's `/releases/latest` auto-updater feed.

## Device Compatibility Table

| Device | Codename | Download | Status |
| :--- | :--- | :--- | :--- |
| **AYN Thor** *(Snapdragon 8 Gen 2)* | `ayn-thor` | `gemmaturbo-os-v2.5.1-thor.zip` *(overlay)* | Testing (microSD only; MR `!9646` if not in default `pmaports`) |
| **Any ARM64 Linux Handheld** *(ROCKNIX, Armbian, postmarketOS)* | Universal | `gemma-node-overlay-v8.5.0.tar.gz` | Ready |
| **Any Android Handheld, Phone, or Tablet** | Universal | `gemma-node-overlay-v8.5.0.tar.gz` → `Launch-Node-Termux.sh` | Ready (zero flashing) |

> **Important:** Bare-metal `.img.xz` images are **device-specific**. Do **not** flash an `ayn-thor` image onto a different handheld model—use the universal tarball or Termux setup instead.

## Boot Controls (AYN Thor)
- **Power + Volume Down:** Opens the LK / OpenABL bootloader menu to switch default boot mode between **Android** and **Linux / Loader**.
- **Power + Volume Up:** One-time boot override back to **Android** without changing your default setting.
