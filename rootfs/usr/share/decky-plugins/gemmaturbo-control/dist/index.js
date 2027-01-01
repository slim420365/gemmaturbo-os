(function(){
  const R = window.SP_REACT;
  const DFL = window.DFL || {};
  const callBackend = async (method, args = {}) => {
    if (window.DeckyPluginLoader && window.DeckyPluginLoader.callPluginMethod) {
      const res = await window.DeckyPluginLoader.callPluginMethod("GemmaTurbo Control", method, args);
      return res && res.result !== undefined ? res.result : res;
    }
    return {};
  };

  function Content() {
    const [st, setSt] = R.useState(null);
    const refresh = () => callBackend("get_status").then(d => d && setSt(d)).catch(() => {});
    R.useEffect(() => {
      refresh();
      const id = setInterval(refresh, 3000);
      return () => clearInterval(id);
    }, []);

    const PanelSection = DFL.PanelSection || (({title, children}) => R.createElement("div", {style:{padding:"8px"}}, R.createElement("b", null, title), children));
    const PanelSectionRow = DFL.PanelSectionRow || (({children}) => R.createElement("div", {style:{margin:"6px 0"}}, children));
    const ButtonItem = DFL.ButtonItem || (({children, onClick}) => R.createElement("button", {onClick, style:{width:"100%", padding:"8px"}}, children));
    const ToggleField = DFL.ToggleField || (({label, checked, onChange}) =>
      R.createElement("button", {onClick: () => onChange(!checked), style:{width:"100%", padding:"8px"}}, `${label}: ${checked ? "ON" : "OFF"}`)
    );
    const SliderField = DFL.SliderField || (({label, value, min, max, onChange}) =>
      R.createElement("div", {style:{width:"100%"}},
        R.createElement("div", {style:{fontSize:"12px", marginBottom:"4px"}}, `${label}: ${value}%`),
        R.createElement("input", {type:"range", min, max, value, onChange: (e) => onChange(Number(e.target.value)), style:{width:"100%"}})
      )
    );

    const mode = (st && st.mode) || "gaming";
    const th = (st && st.thermals) || {};
    const fan = (st && st.fan) || {};
    const bat = (st && st.battery) || {};
    const mem = (st && st.memory) || {};
    const br = (st && st.brightness) || {top: 100, bottom: 100, dual: 100};
    const vol = (st && st.volume) || {percent: 50, muted: false};

    return R.createElement("div", null,
      R.createElement(PanelSection, {title: "AYN Thor Telemetry"},
        R.createElement(PanelSectionRow, null,
          R.createElement("div", {style:{fontSize:"12px", opacity:0.9, lineHeight:"1.5"}},
            `Mode: ${mode.toUpperCase()} | Ollama: ${st && st.ollama_active ? "ON" : "OFF"}`,
            R.createElement("br"),
            `CPU ${th.cpu_c || "--"}°C · GPU ${th.gpu_c || "--"}°C · Fan ${fan.rpm || 0} RPM`,
            R.createElement("br"),
            `Bat ${bat.capacity || "--"}% (${bat.watts || 0}W) · RAM ${mem.available_gb || "--"}G Free`,
            st && st.tailscale_ip ? R.createElement("div", null, `Tailscale: ${st.tailscale_ip}`) : null
          )
        ),
        R.createElement(PanelSectionRow, null,
          R.createElement(ButtonItem, {
            onClick: () => callBackend("turbo_ram").then(d => d && setSt(d)).catch(() => {})
          }, st && st.turbo_result && st.turbo_result.ok
            ? `⚡ Turbo RAM (+${st.turbo_result.reclaimed_mb >= 1024 ? (st.turbo_result.reclaimed_mb/1024).toFixed(1) + "G" : st.turbo_result.reclaimed_mb + "M"} Freed)`
            : "⚡ Turbo RAM Boost (Keep Game Safe)")
        )
      ),
      R.createElement(PanelSection, {title: "Dual OLED Brightness & Audio"},
        R.createElement(PanelSectionRow, null,
          R.createElement(SliderField, {
            label: "Top Screen (DSI-2)",
            value: br.top !== undefined ? br.top : 100,
            min: 1,
            max: 100,
            step: 1,
            showValue: true,
            onChange: (v) => callBackend("set_brightness", {target: "top", percent: Math.round(v)}).then(setSt)
          })
        ),
        R.createElement(PanelSectionRow, null,
          R.createElement(SliderField, {
            label: "Bottom Screen (DSI-1)",
            value: br.bottom !== undefined ? br.bottom : 100,
            min: 0,
            max: 100,
            step: 1,
            showValue: true,
            onChange: (v) => callBackend("set_brightness", {target: "bottom", percent: Math.round(v)}).then(setSt)
          })
        ),
        R.createElement(PanelSectionRow, null,
          R.createElement(SliderField, {
            label: "Dual Screen (Match Both)",
            value: br.dual !== undefined ? br.dual : 100,
            min: 1,
            max: 100,
            step: 1,
            showValue: true,
            onChange: (v) => callBackend("set_brightness", {target: "both", percent: Math.round(v)}).then(setSt)
          })
        ),
        R.createElement(PanelSectionRow, null,
          R.createElement(SliderField, {
            label: vol.muted ? "Master Volume (MUTED)" : "Master Volume",
            value: vol.percent !== undefined ? vol.percent : 50,
            min: 0,
            max: 100,
            step: 1,
            showValue: true,
            onChange: (v) => callBackend("set_volume", {percent: Math.round(v)}).then(setSt)
          })
        ),
        R.createElement(PanelSectionRow, null,
          R.createElement(ButtonItem, {layout:"below", onClick: () => callBackend("toggle_mute").then(setSt)},
            vol.muted ? "Unmute Audio" : "Mute Audio")
        )
      ),
      R.createElement(PanelSection, {title: "AI Mode Switcher"},
        R.createElement(PanelSectionRow, null,
          R.createElement(ButtonItem, {layout:"below", onClick: () => callBackend("set_mode", {mode:"workstation"}).then(setSt)},
            mode === "workstation" ? "● Standalone Workstation (Active)" : "Standalone Workstation")
        ),
        R.createElement(PanelSectionRow, null,
          R.createElement(ButtonItem, {layout:"below", onClick: () => callBackend("set_mode", {mode:"accelerator"}).then(setSt)},
            mode === "accelerator" ? "● Accelerator Node + Lid Guard (Active)" : "Accelerator Node (Headless Server)")
        ),
        R.createElement(PanelSectionRow, null,
          R.createElement(ButtonItem, {layout:"below", onClick: () => callBackend("set_mode", {mode:"gaming"}).then(setSt)},
            mode === "gaming" ? "● Gaming Standby (AI Off)" : "Gaming Standby (Free RAM)")
        )
      ),
      R.createElement(PanelSection, {title: "Thor Hardware Controls"},
        R.createElement(PanelSectionRow, null,
          R.createElement(ToggleField, {
            label: "100% Offline Air-Gap Mode",
            checked: !!(st && st.offline_mode),
            onChange: (v) => callBackend("set_offline", {enabled: v}).then(setSt)
          })
        ),
        R.createElement(PanelSectionRow, null,
          R.createElement(ToggleField, {
            label: "Adreno 740 Vulkan (Ollama)",
            checked: !!(st && st.vulkan_enabled),
            onChange: (v) => callBackend("set_vulkan", {enabled: v}).then(setSt)
          })
        ),
        R.createElement(PanelSectionRow, null,
          R.createElement(ButtonItem, {layout:"below", onClick: () => callBackend("launch_bottom_deck")},
            "Launch Bottom AI Deck (DSI-1)")
        ),
        R.createElement(PanelSectionRow, null,
          R.createElement(ButtonItem, {layout:"below", onClick: () => callBackend("set_rgb", {state: (st && st.rgb_state === "thinking") ? "restore" : "thinking"}).then(setSt)},
            "Toggle Joystick RGB AI Pulse")
        )
      )
    );
  }

  if (window.DeckyPluginLoader && window.DeckyPluginLoader.definePlugin) {
    window.DeckyPluginLoader.definePlugin(() => ({
      name: "GemmaTurbo Control",
      title: R.createElement("div", null, "GemmaTurbo Control"),
      content: R.createElement(Content),
      icon: R.createElement("span", {style:{fontWeight:700}}, "⚡"),
      onDismount() {}
    }));
  }
})();
