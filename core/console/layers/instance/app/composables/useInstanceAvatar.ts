// The signed-in Director's image, set and removed on the page Instance. Who they are is the console's one read of it (`speakerRead`): the header, the cards and the conversations draw what an act leaves.
export function useInstanceAvatar() {
  const api = useInstanceApi();
  const asyncData = useRead(...readOf(speakerRead()));
  const { data: persona, refresh } = asyncData;
  // The header holds this read, so a page reached by a link would ask nothing: the image may have changed elsewhere, in another tab or by `debussy director avatar`.
  if (!import.meta.server && !hydrates(useNuxtApp())) void refresh({ dedupe: "defer" });
  const sending = useAct();
  const send = (image: Blob) => sending.run(async () => { await api.setAvatar(image, persona.value?.avatar); await refresh(); });
  const removing = useAct();
  const remove = () => removing.run(async () => { await api.clearAvatar(persona.value?.avatar); await refresh(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return {
    ready, persona,
    send, sending: sending.busy, sendFailure: sending.failure,
    remove, removing: removing.busy, removeFailure: removing.failure,
  };
}
