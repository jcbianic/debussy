export function useInstanceAvatar() {
  const api = useInstanceApi();
  const asyncData = useRead(...readOf(instanceReads(api).persona()));
  const { data: persona } = asyncData;
  // A tab keeps the image an address gave it, so none serves twice: each change has a new one, and a tab that comes by a link starts at its clock, since the image may have
  // changed elsewhere. 0, the header's address, is for a page the server drew.
  const stamp = useState("director-image", () => (import.meta.server ? 0 : Date.now()));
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
