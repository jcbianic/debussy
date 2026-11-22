// The command that opens the page: its id is the extension's own, chosen by the instance in `[shortcuts]` like any other; its act is the plugin's.
export default defineAppConfig({
  extensionCommands: [{ id: "usage.open", label: tk("usage.open"), icon: "i-lucide-chart-no-axes-column", keys: ["g u"] }],
});
