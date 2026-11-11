// The Director's image, for the Instance page: how they are shown (name, has an image), and the acts: send an image, remove it. `stamp`
// changes with each act, in the image's address, for it to be read again where it is drawn.
export function useInstanceAvatar() {
  const api = useInstanceApi();
  const asyncData = useAsyncData("director-persona", () => api.persona());
  const { data: persona } = asyncData;
  const stamp = ref(0);
  const sending = useAct();
  const send = (image: Blob) => sending.run(async () => { persona.value = await api.setAvatar(image); stamp.value++; });
  const removing = useAct();
  const remove = () => removing.run(async () => { persona.value = await api.clearAvatar(); stamp.value++; });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return {
    ready, persona, stamp,
    send, sending: sending.busy, sendFailure: sending.failure,
    remove, removing: removing.busy, removeFailure: removing.failure,
  };
}
