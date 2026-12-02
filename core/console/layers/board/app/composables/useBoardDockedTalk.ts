// A board steward's conversation docked beside the page (above 1100 px): while it is open, the rail folds into its gutter and the navigation into its icons so that the drawing keeps its width.
// It only sets the folds the shell keeps for a page's room (`squeezed`, never remembered): the Director's preference for the rail is never written, and what was folded before is folded after.
export function useBoardDockedTalk(open: Ref<boolean>) {
  const aside = useAside();
  const sidebar = useState("sidebar-squeezed", () => false);
  const docked = computed(() => open.value && !aside.narrow.value);
  let before: { aside: boolean; sidebar: boolean } | null = null;
  const dock = (on: boolean) => {
    if (on && !before) { before = { aside: aside.squeezed.value, sidebar: sidebar.value }; aside.squeezed.value = true; sidebar.value = true; }
    else if (!on && before) { aside.squeezed.value = before.aside; sidebar.value = before.sidebar; before = null; }
  };
  watch(docked, dock, { immediate: true });
  onBeforeUnmount(() => dock(false));
  return { docked };
}
