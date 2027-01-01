/* Gemma Suite v10.5.2 — eGPU Status & Safe Undock Button (Pro Mode) */
(() => {
  function mount() {
    const bar = document.getElementById("gsBeginnerBar");
    if (!bar || document.getElementById("gsUndockBtn")) return;
    const btn = document.createElement("button");
    btn.id = "gsUndockBtn";
    btn.setAttribute("data-pro-only", "true");
    btn.title = "Unload active models from eGPU/GPU VRAM before unplugging";
    btn.textContent = "Safe Undock eGPU";
    btn.onclick = async () => {
      btn.textContent = "Unloading VRAM...";
      try {
        const res = await fetch("/api/egpu/safe-undock", { method: "POST" }).then(r => r.json());
        btn.textContent = res.safe_to_disconnect ? "Safe to Unplug" : "Check VRAM";
        setTimeout(() => { btn.textContent = "Safe Undock eGPU"; }, 4000);
      } catch (_) {
        btn.textContent = "Safe Undock eGPU";
      }
    };
    bar.insertBefore(btn, bar.firstChild);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else setTimeout(mount, 150);
})();
