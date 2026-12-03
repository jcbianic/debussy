// The scene of the instance's waiting screen, for the layout to hand to `useCurtain` (which keeps it in the browser). Read in the browser
// only, once per load, and never again: the scene weighs up to 512 KB, and a server read would carry it in every page's SSR payload.
// `scene`: the text; null: the lake (the instance declares none, or the core refused it: 422); undefined: not read, or the server did not answer.
export function useInstanceCurtain() {
  const api = useInstanceApi();
  const scene = ref<string | null | undefined>(undefined);
  onMounted(async () => {
    try { scene.value = (await api.curtain()).scene ?? null; }
    catch (e) { if ((e as { statusCode?: number }).statusCode === 422) scene.value = null; }   // refused: the lake; unreachable: the kept one stays
  });
  return { scene };
}
