# Handheld Game Mode ↔ AI Mode Guide (Gemma Suite v9.14.4 / GemmaTurbo OS v2.7.0)

Built for **Armada OS**, Bazzite, SteamOS, ROCKNIX, and generic gaming Linux handhelds.
Use **Alpine Linux** for dedicated headless AI nodes salvaging older hardware; use **Armada OS** on gaming handhelds that switch between games and local/mesh AI.

## One-Command Switching (Game ↔ AI)
Run from terminal, or bind to a single desktop/Steam shortcut:

```sh
# One-tap flip between Game Mode and AI Mode
~/.local/share/gemma-node/gemma-node-mode-switch.sh toggle

# Explicitly enter ultra-clean Game Mode (0 AI background services)
~/.local/share/gemma-node/gemma-node-mode-switch.sh game

# Explicitly enter optimized AI Mode (Ollama + Node Agent + health check)
~/.local/share/gemma-node/gemma-node-mode-switch.sh ai

# Check active mode, running daemons & free RAM
~/.local/share/gemma-node/gemma-node-mode-switch.sh status
```

## What Game Mode Trims
When you switch to **Game Mode**, the switcher:
- Unloads active models from VRAM (`/api/egpu/safe-undock` + `ollama stop`).
- Stops `gemma-node`, `gemma-node-auto-update.timer`, `ollama`, `llama-server`, and `rpc-server`.
- Removes stale PID files and flushes page caches when invoked with root privileges.
- Leaves **zero** AI background polling or daemons competing for RAM, VRAM, or CPU while gaming.

## What AI Mode Optimizes
When you switch to **AI Mode**, the switcher:
- Applies the `performance` CPU governor when writable.
- Exports `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`, and `OLLAMA_KEEP_ALIVE=15m`.
- Starts `ollama`, `gemma-node`, and the auto-update timer (systemd user/system or OpenRC).
- Checks `http://127.0.0.1:8421/health` and confirms readiness.

## Optional Desktop Shortcut (Armada OS / Linux)
Create `~/.local/share/applications/gemma-mode-toggle.desktop`:

```ini
[Desktop Entry]
Name=Toggle Game / AI Mode
Comment=Flip handheld between clean Game Mode and optimized AI Mode
Exec=sh -c "$HOME/.local/share/gemma-node/gemma-node-mode-switch.sh toggle; sleep 2"
Terminal=true
Type=Application
Categories=Utility;
```
