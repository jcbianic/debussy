// The page's entry in the sidebar under the Home (ADR 0057): its `g u` shortcut is chosen by the instance in `[shortcuts]` as `go.usage`. No settings: the instance's `board` is the agent's to edit.
export default defineAppConfig({
  extensionNav: [{ extension: "usage", to: "/usage", label: tk("usage.title"), icon: "i-lucide-chart-no-axes-column", keys: ["g u"] }],
});
