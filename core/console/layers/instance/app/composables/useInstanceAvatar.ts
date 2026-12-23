export function useInstanceAvatar() {
  const api = useInstanceApi();
  const asyncData = useRead(...readOf(instanceReads(api).persona()));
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
