// read as the page opens and after the region's acts, never on a period
export function useInstanceLogins() {
  const api = useInstanceApi();
  const asyncData = useRead(...readOf(instanceReads(api).logins()), { default: () => null });
  const { data: logins, refresh, error } = asyncData;
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  async function invite(login: string, name: string) {
    const invited = await api.invite(login, name);
    await refresh();
    return invited;
  }
  async function revoke(login: string) {
    await api.revoke(login);
    await refresh();
  }
  return { ready, logins, error, refresh, invite, revoke };
}
