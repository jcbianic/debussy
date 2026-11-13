// The command the layer gives the keyboard: its id is the extension's own, chosen by the instance in `[shortcuts]` like any other.
export default defineAppConfig({
  extensionCommands: [{ id: "probe.fill", label: "Écrire dans le champ actif (sonde)", icon: "i-lucide-pen-line", keys: ["meta+shift+u"] }],
});
