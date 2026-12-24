export function useInstance() {
  const api = useInstanceApi();
  const asyncData = useRead(...readOf(instanceReads(api).about()));
  const { data: about, error } = asyncData;
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);

  const updates = browserReads(() => useInstanceUpdate(), useRoute().path === "/instance");   // it serves the pill and the rail's hint, never the frame (card 596), but on the page it is drawn on
  // What runs changed under the open console (an update, then a restart): `About` is read again, never left behind the check.
  watch(() => updates.update.value?.running, (running) => {
    if (running && about.value && !about.value.commit && about.value.debussy !== running) void asyncData.refresh();
  });

  return { ready, about, error, ...updates };
}

export const useInstanceIconStamp = () => useState("instance-icon", () => 0);
