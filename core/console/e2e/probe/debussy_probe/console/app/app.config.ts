// The command the layer gives the keyboard has the extension's own id, chosen by the instance in `[shortcuts]` like any other. Its sidebar entry and the address of its settings are the page below (`extensionNav`, ADR 0057 D11).
export default defineAppConfig({
  extensionCommands: [{ id: "probe.fill", label: tk("probe.fill"), icon: "i-lucide-pen-line", keys: ["meta+shift+u"] }],
  extensionNav: [{ extension: "probe", to: "/probe", label: tk("probe.title"), icon: "i-lucide-flask-conical", settings: "/probe" }],
});
