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

    const mode = (st && st.mode) || "gaming";
    const th = (st && st.thermals) || {};
    const fan = (st && st.fan) || {};
    const bat = (st && st.battery) || {};
    const mem = (st && st.memory) || {};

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
