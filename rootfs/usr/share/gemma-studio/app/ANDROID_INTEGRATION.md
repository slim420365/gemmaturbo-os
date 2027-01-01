# Gemma Suite Ecosystem — Android Companion Integration Contract (v1.1)

This contract lets any Android APK (`com.gemmasuite.companion`, Kotlin + Jetpack Compose or legacy WebView shell) connect automatically to **Gemma Studio v12.3.4+** desktop hosts and **GemmaTurbo OS v2.7.0+** appliances with zero manual port guesswork.

## 1. Automatic Port Discovery & LAN Resolution
- **mDNS Service Type:** `_gemma-node._tcp`
- **Default Ports:**
  - `8420` — Gemma Studio HTTP API & Web UI (live port read from `GEMMA_STUDIO_PORT`)
  - `8788` — Legacy pre-v9.0 fallback **only** (never primary; included in `probe_order`)
  - `8790` — Gemma Node Agent HTTP API (health, mode, thermal, OLED dim, fan control)
  - `50052` — `llama.cpp` `rpc-server` tensor pool worker port
- **Client Probe Order:**
  1. Port explicitly advertised in the scanned QR `pair_uri` or mDNS TXT record
  2. Live default `8420`
  3. Legacy fallback `8788` (only if `8420` does not respond to `/api/ecosystem/info`)

## 2. Ecosystem & Companion Handshake
- **`GET /api/ecosystem/info`** (unauthenticated)
  Returns `ecosystem`, `protocol: "1.1"`, `studio_version`, `mdns_service`, `ports` (including `studio`, `legacy_studio_fallback`, and `probe_order`), and exact route paths for pairing, cluster health, chat, companion endpoints, and RPC binaries.
- **`GET /api/companion/contract`** (unauthenticated)
  Returns the full resolved `base_url`, `ports`, `probe_order`, `mdns_service`, `override_chips`, and companion endpoint map using the live `GEMMA_STUDIO_PORT`.

## 3. One-Tap QR / PIN Pairing
1. On the Primary Desktop host, call **`POST /api/cluster/pair/create`** (or **`GET /api/companion/qr-payload`**), which returns the live host IP, live Studio port, `pair_uri` (`gemma://pair?h=<ip>:8420&p=<pin>`), and QR JSON valid for 5 minutes.
2. Android scans the QR code (or user types the IP + 6-digit PIN) and calls:
   ```http
   POST http://<host_ip>:<resolved_port>/api/cluster/pair/confirm
   Content-Type: application/json

   {
     "pin": "482910",
     "name": "Android Node",
     "host": "<android_lan_ip>",
     "port": 8790,
     "rpc_port": 50052,
     "device_type": "android",
     "link_type": "lan"
   }
   ```
   (Default `<resolved_port>` is **`8420`**; fall back to `8788` only for pre-v9.0 hosts.)
3. Store the returned `pairing_token` in Android `EncryptedSharedPreferences` (API 23+) or app-private storage (API 21–22) and send it on node requests via `X-Gemma-Token: <pairing_token>`.

## 4. Cluster Monitoring & RTT Recommendations
- **`GET /api/cluster/status`** returns all N paired peers with live `rtt_ms`, `online`, and `recommendation` (`"rpc_pool_ready"` when RTT `< 3 ms`, `"offload_recommended"` for `3–10 ms`, else `"offload_recommended_slow"`).

## 5. Extra Brain Mode (Android Worker / Phone Rack)
- Expose local node status/thermal/mode/OLED-dim endpoints on port `8790`.
- Ship an ABI-matched `rpc-server` binary (`arm64-v8a` / `armeabi-v7a`) or download via `/api/mesh/binaries/status`.
- Gate heavy inference on `BatteryManager` charging status + battery temperature watchdog (`>= 42°C` pause RPC, `>= 46°C` idle).
- Register with `device_type: "android"` on port `50052`.
