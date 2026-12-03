// The scene of the instance's waiting screen, for the layout to hand to `useCurtain` (which keeps it in the browser). Read in the browser
// only (`server: false`), once per load: the scene weighs up to 512 KB, and a server read would carry it in every page's SSR payload.
// `scene`: the text; null: the lake (the instance declares none, or the core refused it: 422); undefined: not read, or the server did not answer.
export function useInstanceCurtain() {
  const api = useInstanceApi();
  const { data, status } = useRead("instance-curtain", async () => {
    try { return (await api.curtain()).scene ?? null; }
    catch (e) { if ((e as { statusCode?: number }).statusCode === 422) return null; throw e; }   // refused: the lake; unreachable: the kept one stays
  }, { server: false, immediate: true });
  const scene = computed<string | null | undefined>(() => (status.value === "success" ? (data.value ?? null) : undefined));
  return { scene };
}
