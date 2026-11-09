// How the console reads the gateway: with the Director's session (ADR 0023). During SSR, the browser's cookie goes along
// (`useRequestFetch`); in the browser, a read refused because the session is over (401) leads back to the door, the page shown kept
// in `then`, rather than saying the same refusal on every tick. On /login, a 401 is a wrong key: the page says it. Every `use*Api`
// reads through it, never through `$fetch`.
export function useGateway(): typeof $fetch {
  if (import.meta.server) return useRequestFetch();
  const router = useRouter();
  return $fetch.create({
    onResponseError({ response }) {
      const at = router.currentRoute.value;
      if (response.status === 401 && at.path !== "/login") navigateTo({ path: "/login", query: { then: at.fullPath } });
    },
  });
}
