// The instance that runs (read once, shared under the key "instance": the page and the navigation entry both read it), and its
// updates (useInstanceUpdate).
export function useInstance() {
  const api = useInstanceApi();
  const asyncData = useRead("instance", () => api.about());
  const { data: about, error } = asyncData;
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);

  const updates = browserReads(() => useInstanceUpdate());   // it serves the pill and the rail's hint, never the frame (card 596)
  // What runs changed under the open console (an update, then a restart): `About` is read again, never left behind the check.
  watch(() => updates.update.value?.running, (running) => {
    if (running && about.value && !about.value.commit && about.value.debussy !== running) void asyncData.refresh();
  });

  return { ready, about, error, ...updates };
}

/** How many times the console has written the instance's icon since it opened: in its address, for an icon written over the declared
 * one (same path) to be read again everywhere it is drawn (the brand, the navigation, the favicon, the Instance page). */
export const useInstanceIconStamp = () => useState("instance-icon", () => 0);
