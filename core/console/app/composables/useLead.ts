// Where a gesture leads once the gateway has answered: to the page it opens, if the reader is still on the one they made it from. Who went elsewhere meanwhile stays there.
// A page is its path: a tab, a filter or an anchor does not leave it. It is left from the click (`useAskedPage`), before the next one is there: to go then would cancel the reader's own move.
export function useLead() {
  const { currentRoute } = useRouter();
  const asked = useAskedPage();
  const page = () => `${currentRoute.value.path} ${asked.value.replace(/[?#].*/, "")}`;   // both: what is asked says nothing of the door
  /** Called as the gesture is sent, before any wait: it notes the page, and gives what leads from there, called as `navigateTo` is. */
  return () => {
    const from = page();
    return async (...to: Parameters<typeof navigateTo>) => { if (page() === from) await navigateTo(...to); };
  };
}
