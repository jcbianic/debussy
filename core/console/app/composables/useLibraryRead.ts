// A list of the Library, read by the layout rather than by the page that draws it: once on each arrival on a view, never when the route moves
// from one view to another, and again on the next arrival. `onLibrary` says whether the page shown is a view of the Library.
export function useLibraryRead<T>(key: string, fetch: () => Promise<T>, onLibrary: () => boolean) {
  const read = useAsyncData<T>(key, fetch, { server: false, lazy: true, immediate: false });
  watch(onLibrary, (on) => { if (on && !import.meta.server) void read.refresh(); }, { immediate: true });   // the browser reads: a refresh on the server would read for the render, and the tabs would hydrate on figures
  return read;
}
