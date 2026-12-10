// The page's entry in the sidebar, under the Home (ADR 0057, D11): its keys, `g u`, are chosen by the instance in `[shortcuts]` by the id `go.usage`. The extension has no settings: the instance's `board` is the agent's to edit.
export default defineAppConfig({
  extensionNav: [{ extension: "usage", to: "/usage", label: tk("usage.title"), icon: "i-lucide-chart-no-axes-column", keys: ["g u"] }],
});
