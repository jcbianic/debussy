// A list of the Library, read by the layout rather than by the page that draws it: once on each arrival on a view, never when the route moves
// from one view to another, and again on the next arrival. `onLibrary` says whether the page shown is a view of the Library. The server reads
// what the view draws, which its meta says (`reads`, each `soon`), and the browser the rest, which the tabs count, as soon as the page is there.
import type { ConsoleRead } from "./useRead";

export function useLibraryRead<T>(read: ConsoleRead<T | undefined>, onLibrary: () => boolean) {
  const route = useRoute();
  const drawn = () => onLibrary() && !!route.meta.reads?.(route).some(({ key }) => key === read.key);
  const list = useRead<T | undefined>(read.key, read.fetch, { lazy: true, server: drawn(), immediate: onLibrary() });
  watch(onLibrary, (on) => { if (on) void (drawn() ? list.refresh() : nextTick(() => list.refresh())); });   // what the view draws first: the gateway answers one read at a time
  return list;
}
