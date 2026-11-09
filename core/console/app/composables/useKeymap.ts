// The console's keyboard (ADR 0024; app/utils/keys.ts): the commands a page declares while it is shown (useCommands), and the keymap
// the layout alone resolves and binds, once for the whole console (useKeymap): no other defineShortcuts binds a command. Escape stays
// what closes what is open (a drawer, a panel, a dialog): no command, and not chosen by the instance.

/** The palette, open or not: ⌘K or ?, and from anywhere the layout or a page opens it. */
export const usePalette = () => useState("palette-open", () => false);

/** The commands of the pages shown: each page's own, while it is mounted (in the browser only: the server binds no key). */
const usePageCommands = () => useState<(() => readonly Command[])[]>("page-commands", () => []);

/** For a page: its own commands (a view, a step through what it shows), read again as it changes, bound while it is shown and listed
 * first in the palette. */
export function useCommands(commands: () => readonly Command[]) {
  const declared = usePageCommands();
  onMounted(() => { declared.value = [...declared.value, commands]; });
  onBeforeUnmount(() => { declared.value = declared.value.filter((c) => c !== commands); });
}

/** For the layout: every command now (the page's first, then those the layout gives: where to go, the console's gestures), each with
 * the keys the instance chooses (`chosen`, its `[shortcuts]`) or its own, bound to the keyboard; the keymap, for the palette and the
 * tooltips. */
export function useKeymap(commands: () => readonly Command[], chosen: () => Readonly<Record<string, readonly string[]>> | undefined) {
  const page = usePageCommands();
  const bound = computed(() => keymap([...page.value.flatMap((c) => c()), ...commands()], chosen() ?? {}));
  defineShortcuts(computed(() => shortcuts(bound.value)));
  return bound;
}
