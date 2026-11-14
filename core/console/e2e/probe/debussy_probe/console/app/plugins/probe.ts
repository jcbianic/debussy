import ProbeButton from "../components/ProbeButton.vue";

export default defineNuxtPlugin(() => {
  const field = useActiveField();
  provideOverlay(ProbeButton);
  provideExtensionActs(() => ({ "probe.fill": field.value ? () => writeField(field.value!, "sonde") : undefined }));
});
