// The command the layer gives the keyboard (ADR 0056, D11b). No default keys: the browsers reserve many chords (Chrome and Edge) and
// AZERTY moves others, and none could be tried here on both; the instance chooses its own in `[shortcuts]` (`"voice.dictate" = "…"`).
export default defineAppConfig({
  extensionCommands: [{ id: "voice.dictate", label: "Dicter dans le champ actif", icon: "i-lucide-mic" }],
});
