export function useInstanceCurtain() {
  const api = useInstanceApi();
  const { data, status } = useRead("instance-curtain", async () => {
    try { return (await api.curtain()).scene ?? null; }
    catch (e) { if ((e as { statusCode?: number }).statusCode === 422) return null; throw e; }
  }, { server: false, immediate: true });
  const scene = computed<string | null | undefined>(() => (status.value === "success" ? (data.value ?? null) : undefined));
  return { scene };
}
