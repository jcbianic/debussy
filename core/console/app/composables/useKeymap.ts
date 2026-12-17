// The console's keyboard (ADR 0031; app/utils/keys.ts): the acts a page gives the commands its meta declares, while it is shown
// (useCommands), and the keymap the layout alone resolves and binds, once for the whole console (useKeymap): no other defineShortcuts binds
// a command. It gives the pages the keymap and the catalogue of every command (useKeyboard: the Raccourcis page lists them). Escape stays
// what closes what is open (a drawer, a panel, a dialog): no command, and not chosen by the instance.
import type { InjectionKey } from "vue";

type Acts = Readonly<Record<string, (() => void) | undefined>>;
interface Keyboard { bound: ComputedRef<BoundCommand[]>; catalogue: ComputedRef<CatalogueEntry[]> }
const KEYBOARD: InjectionKey<Keyboard> = Symbol("keyboard");

/** The palette, open or not: ⌘K or ? opens it, ⌘K closes it. */
export const usePalette = () => useState("palette-open", () => false);

/** The acts of the pages shown, by command id: each page's, while it is mounted (in the browser only: the server binds no key). */
const usePageActs = () => useState<(() => Acts)[]>("page-acts", () => []);

/** The acts of the extensions' commands, by command id: given by a layer's plugin, in the browser only, read again as they change. */
const useExtensionActs = () => useState<(() => Acts)[]>("extension-acts", () => []);

/** For an extension's console layer (its plugin): the acts of the commands it declares in its app config (`extensionCommands`); a command
 * without an act now (`undefined`) is neither bound nor in the palette, as a page's. Once, the layer lives as long as the console. */
export function provideExtensionActs(acts: () => Acts) {
  if (import.meta.client) { const declared = useExtensionActs(); declared.value = [...declared.value, acts]; }
}

/** For a page: the acts of the commands its meta declares (`definePageMeta({ commands })`), by id, read again as they change; a command
 * without an act now (`undefined`) is neither bound nor in the palette.
 * A page may also give an act to a command of the console (`CONSOLE_COMMANDS`) that its meta does not declare: the layout takes it when it has none
 * of its own now (j / k on the artifact's threads, ADR 0031, amendment of card 543). */
export function useCommands(acts: () => Acts) {
  const declared = usePageActs();
  onMounted(() => { declared.value = [...declared.value, acts]; });
  onBeforeUnmount(() => { declared.value = declared.value.filter((a) => a !== acts); });
}

/** For the layout: every command now (the page's first, then where to go, then the console's gestures that have an act), each with the
 * keys the instance chooses (`chosen`, its `[shortcuts]`) or its own, bound to the keyboard; the keymap, for the palette and the
 * tooltips. It gives the pages the keymap and the catalogue (useKeyboard). Every command says what it is before it runs (ADR 0086,
 * `emitConsoleEvent`): by its key, `via: "key"`; `run(id)`, the palette's, `via: "palette"`. */
export function useKeymap(o: { destinations: () => readonly Destination[]; acts: (page: Acts) => Partial<Record<ConsoleCommandId, () => void>>;
  chosen: () => Readonly<Record<string, readonly string[]>> | undefined }) {
  const route = useRoute();
  const routes = useRouter().getRoutes();
  const page = usePageActs();
  const extension = useExtensionActs();
  const tongue = useTongue();
  const declared = (useAppConfig().extensionCommands ?? []) as ExtensionCommandSpec[];
  const go = (to: string) => void navigateTo(to);
  const bound = computed(() => {
    const pageActs: Acts = Object.assign({}, ...page.value.map((a) => a()));
    return keymap([
    ...pageCommands(route.meta.commands, pageActs, tongue.value),
    ...o.destinations().map((d) => goCommand(d, go)),
    ...consoleCommands(o.acts(pageActs), tongue.value),
    ...extensionCommands(declared, Object.assign({}, ...extension.value.map((a) => a())), tongue.value),
  ], o.chosen() ?? {});
  });
  const pages = [...new Set(routes.flatMap((r) => (r.meta.commands ? [r.meta.commands] : [])))];
  const catalogue = computed(() => keyCatalogue([
    ...o.destinations().map((d) => goCommand(d, go)),
    ...consoleSpecs(tongue.value),
    ...extensionSpecs(declared, tongue.value),
  ], pages, o.chosen() ?? {}, tongue.value));
  defineShortcuts(computed(() => shortcuts(bound.value.map((c) => announced(c, "key", emitConsoleEvent)), () => import.meta.client && typing(document.activeElement as HTMLElement | null))));
  // A symbol key made with ⌥ or AltGr (a keyboard where `{` or `]` needs it): defineShortcuts drops it, this answers it (symbolUnderAlt; ADR 0031 D3).
  if (import.meta.client) {
    const onKey = (e: KeyboardEvent) => {
      const found = typing(e.target as HTMLElement | null) ? undefined : symbolUnderAlt(bound.value, { key: e.key, altKey: e.altKey, ctrlKey: e.ctrlKey, metaKey: e.metaKey, altGraph: e.getModifierState("AltGraph") });
      if (found) { e.preventDefault(); announced(found, "key", emitConsoleEvent).run(); }
    };
    onMounted(() => document.addEventListener("keydown", onKey, true));
    onBeforeUnmount(() => document.removeEventListener("keydown", onKey, true));
  }
  const run = (id: string) => { const c = bound.value.find((b) => b.id === id); if (c) announced(c, "palette", emitConsoleEvent).run(); };
  return { bound, catalogue, run };
}

/** For the layout: gives the pages the keymap and the catalogue `useKeymap` made (they read them with `useKeyboard`). */
export function provideKeyboard(keyboard: Keyboard) {
  provide(KEYBOARD, keyboard);
}

/** For a page: the keymap now, and the catalogue of every command (the Raccourcis page); empty out of the layout. */
export function useKeyboard(): Keyboard {
  return inject(KEYBOARD, () => ({ bound: computed(() => []), catalogue: computed(() => []) }), true);
}
