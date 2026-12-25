export function useBoardNav(): ComputedRef<{ items: NavItem[]; apart: NavItem[] }> {
  const { boards } = useBoardList();
  const tongue = useTongue();
  const { data: counts } = usePolledRead(...readOf(boardReads().counts()), { ms: SHELL_MS });
  return computed(() => boardNav(boards.value, counts.value, tongue.value));
}
