import ProbeButton from "../components/ProbeButton.vue";

export default defineNuxtPlugin(() => {
  const field = useActiveField();
  provideOverlay(ProbeButton);
  // The hook of ADR 0085: what the console tells a layer, kept where the e2e reads it (a real build, as D12 proves the others).
  const heard: ConsoleEvent[] = [];
  (window as unknown as { __consoleEvents: ConsoleEvent[] }).__consoleEvents = heard;
  onConsoleEvent((event) => heard.push(event));
  provideExtensionActs(() => ({ "probe.fill": field.value ? () => writeField(field.value!, "sonde") : undefined }));
});
