import type { InjectionKey } from "vue";

type Acts = Readonly<Record<string, (() => void) | undefined>>;
interface Keyboard { bound: ComputedRef<BoundCommand[]>; catalogue: ComputedRef<CatalogueEntry[]> }
const KEYBOARD: InjectionKey<Keyboard> = Symbol("keyboard");

export const usePalette = () => useState("palette-open", () => false);

const usePageActs = () => useState<(() => Acts)[]>("page-acts", () => []);

const useExtensionActs = () => useState<(() => Acts)[]>("extension-acts", () => []);

export function provideExtensionActs(acts: () => Acts) {
  if (import.meta.client) { const declared = useExtensionActs(); declared.value = [...declared.value, acts]; }
}

export function useCommands(acts: () => Acts) {
  const declared = usePageActs();
  onMounted(() => { declared.value = [...declared.value, acts]; });
  onBeforeUnmount(() => { declared.value = declared.value.filter((a) => a !== acts); });
}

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

export function provideKeyboard(keyboard: Keyboard) {
  provide(KEYBOARD, keyboard);
}

export function useKeyboard(): Keyboard {
  return inject(KEYBOARD, () => ({ bound: computed(() => []), catalogue: computed(() => []) }), true);
}
