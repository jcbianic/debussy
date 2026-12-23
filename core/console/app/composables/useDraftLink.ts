/* The way from a page to the header's draft indicator, which shows what waits to be published: whether something waits (what the header already
   read, no read of its own) and the act that opens it. */
export function useDraftLink() {
  const draft = useNuxtData<{ armed: boolean; count: number }>("instance-draft").data;
  const open = useState("instance-draft-open", () => false);
  return { open, waiting: computed(() => !!draft.value?.armed && draft.value.count > 0), show: () => { open.value = true; } };
}
