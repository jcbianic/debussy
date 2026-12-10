// The logins region's read (card 449, GET /director/logins): the logins and their state, and whether the browser is at the hub's machine.
// Read as the page opens and after the region's acts, never on a period: it is a read of a file, outside the ledger.
// The act: an invitation (POST /director/logins/{login}/invite), whose secret the region makes a link of; the list is read again after it.
export function useInstanceLogins() {
  const api = useInstanceApi();
  const asyncData = useRead("instance-logins", () => api.logins(), { default: () => null });
  const { data: logins, refresh, error } = asyncData;
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  /** Invites `login` (or makes an invited one's link again) and reads the list again; throws the gateway's refusal. */
  async function invite(login: string, name: string) {
    const invited = await api.invite(login, name);
    await refresh();
    return invited;
  }
  return { ready, logins, error, refresh, invite };
}
