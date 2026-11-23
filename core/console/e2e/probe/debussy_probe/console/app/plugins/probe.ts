import ProbeButton from "../components/ProbeButton.vue";

export default defineNuxtPlugin(() => {
  const field = useActiveField();
  provideOverlay(ProbeButton);
  // The hook of ADR 0086: what the console tells a layer, kept where the e2e reads it (a real build, as D12 proves the others).
  const heard: ConsoleEvent[] = [];
  // In the browser alone: the plugin runs on the server too, where there is no window (every page would answer 500).
  if (import.meta.client) (window as unknown as { __consoleEvents: ConsoleEvent[] }).__consoleEvents = heard;
  onConsoleEvent((event) => heard.push(event));
  provideExtensionActs(() => ({ "probe.fill": field.value ? () => writeField(field.value!, "sonde") : undefined }));
});
