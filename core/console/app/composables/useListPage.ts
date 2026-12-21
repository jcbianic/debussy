export function useListPage(prefix = "") {
  const route = useRoute();
  const router = useRouter();
  const at = computed(() => pageParams(route.query, prefix));
  const write = (next: { page: number; size: number }) => router.replace({ query: withPageParams(route.query, next, prefix) });
  const show = (page: number) => write({ ...at.value, page });
  const resize = (size: number) => write({ page: 1, size });
  const bound = (total: () => number | undefined) => {
    const bounds = computed(() => pageBounds(total() ?? 0, at.value.page, at.value.size));
    watch([bounds, () => total()], ([b, t]) => { if (t !== undefined && b.page !== at.value.page) void show(b.page); }, { immediate: true });
    return bounds;
  };
  return { at, show, resize, bound };
}
