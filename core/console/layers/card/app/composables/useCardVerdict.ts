// The verdict band at a card's foot (Decisions), as the page holds it: unfolded or folded (the page's commands `d` and « Décider » act on it, and
// another card opens it again), and whether its consequences are open. The latter is the viewer's choice for the session, kept in a cookie
// with no `maxAge` (a session cookie), not in the browser's storage: the server rendering reads it, so nothing jumps at hydration.
export function useCardVerdict(id: Ref<string>) {
  const open = ref(true);
  watch(id, () => { open.value = true; });
  const consequences = useCookie<boolean>("card-consequences", { default: () => false, path: "/", sameSite: "lax" });
  return { open, consequences, unfold: () => { open.value = true; }, toggle: () => { open.value = !open.value; } };
}
