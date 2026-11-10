// An open lane: its read (read again and again). The detail page speaks to the gateway only through here.
export function useLane(id: Ref<string>) {
  const api = useLanesApi();
  const { ready, data, error, refresh } = usePolledRead(() => `lane-${id.value}`, () => api.detail(id.value), { watch: [id] });
  return { ready, data, error, refresh };
}
