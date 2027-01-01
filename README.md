# GemmaTurbo OS v5.8.0 — AYN Thor Gaming + AI Max-Performance Edition

Purpose-built exclusively for the **AYN Thor (Snapdragon 8 Gen 2 / Adreno 740 / Dual OLED)** and synced with **Gemma Suite v12.12.0**.

## New in v5.8.0
- **Out-of-the-Gate Gaming Performance**: Preserves & ensures full Adreno 740 Turnip Vulkan, Steam/Proton, FEX-Emu, `gamemode`, and `mangohud` stack; adds 4 GB shader cache, `DXVK_STATE_CACHE=1`, Kernel 7.2.6 native `PROTON_USE_NTSYNC=1`, `WINE_FULLSCREEN_FSR=1`, FEX multiblock JIT tuning, and SteamOS `vm.max_map_count=2147483642`.
- **Maximized Wi-Fi 7 & Bluetooth 5.3 (Qualcomm WCN7850)**: Disables Wi-Fi power-save stutter (`wifi.powersave=2`), adds 16 MB TCP/UDP buffers + `BBR` + `tcp_fastopen=3`, tunes BlueZ (`FastConnectable`, `JustWorksRepairing` for dual-boot controllers, `MultiProfile` for simultaneous gamepad + headset, `Experimental` battery telemetry), and enables WirePlumber `LDAC`, `aptX HD`, `aptX`, `AAC`, and `SBC-XQ` audio codecs.
- **AI Mode CPU / GPU / RAM Optimization (`gemmaturbo-ctl`)**: Targets Snapdragon 8 Gen 2 Prime + Performance cores (`OLLAMA_NUM_THREAD=6`), enables `Q8_0` KV-cache quantization + Flash Attention + Adreno 740 Vulkan device targeting (`GGML_VK_VISIBLE_DEVICES=0`) in Workstation/Accelerator modes, and reclaims 100% of RAM & GPU in Gaming mode.
