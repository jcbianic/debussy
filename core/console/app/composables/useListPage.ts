// A list's page and size, kept in the address under `prefix` (two lists on a page: `given_`, `received_`). A gesture replaces the address,
// never stacks it; the size going back to the first page. `bound(total)` gives the page's bounds and, as soon as the total is known (even
// the first time, with the page rendered by the server), brings an address beyond the last page back to the last.
export function useListPage(prefix = "") {
  const route = useRoute();
  const router = useRouter();
  const at = computed(() => pageParams(route.query, prefix));
  const write = (next: { page: number; size: number }) => router.replace({ query: withPageParams(route.query, next, prefix) });
  const show = (page: number) => write({ ...at.value, page });
  const resize = (size: number) => write({ page: 1, size });
  /** The bounds of the page for a total (`undefined`: not known yet, nothing moves). */
  const bound = (total: () => number | undefined) => {
    const bounds = computed(() => pageBounds(total() ?? 0, at.value.page, at.value.size));
    watch([bounds, () => total()], ([b, t]) => { if (t !== undefined && b.page !== at.value.page) void show(b.page); }, { immediate: true });
    return bounds;
  };
  return { at, show, resize, bound };
}
