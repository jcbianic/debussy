import type { Receipt } from "@contract";
import type { MailThreadView, MailView } from "../../contract-guildery/mail";
import type { ReleaseCommand, ReleaseCommandKind } from "../../contract-guildery/releases";
import { waitingAsks } from "~/utils/mail";
import { refusal } from "~/utils/refusal";

// Le courrier du Directeur lu au cœur (GET /api/mail) et écrit par des commandes (`ask-answer`, `ask-brief`, `mail-send`). Rien n'est simulé :
// sans cœur, ou sur un cœur qui ne le sert pas, `available` est faux et la console cache l'entrée.
export function useMail() {
  const gw = useGateway();
  const view = useState<MailView | null>("mail-view", () => null);
  const served = useState("mail-served", () => true);   // faux dès que le cœur répond 404 : il ne sert pas le courrier
  const error = useState("mail-error", () => "");
  const threads = useState<Record<string, MailThreadView>>("mail-threads", () => ({}));
  const threadError = useState("mail-thread-error", () => "");
  const busy = useState("mail-busy", () => false);

  const available = computed(() => gw.live.value && served.value);
  const can = (kind: ReleaseCommandKind) => available.value && (view.value?.commands ?? []).includes(kind);
  const waiting = computed(() => waitingAsks(view.value?.asks.open ?? []));

  async function refresh() {
    if (!gw.live.value) return;
    try { view.value = await $fetch<MailView>("/api/mail"); served.value = true; error.value = ""; }
    catch (e) {
      const status = (e as { statusCode?: number }).statusCode;
      if (status === 404) served.value = false;
      else error.value = (e as { statusMessage?: string; message?: string }).statusMessage ?? (e as Error).message;
    }
  }

  async function loadThread(id: string) {
    if (!gw.live.value || !id) return;
    try { threads.value = { ...threads.value, [id]: await $fetch<MailThreadView>(`/api/mail/thread/${encodeURIComponent(id)}`) }; threadError.value = ""; }
    catch (e) {
      // 404 : une conversation à venir (aucun message encore) n'est pas une panne.
      if ((e as { statusCode?: number }).statusCode === 404) { const { [id]: _gone, ...rest } = threads.value; threads.value = rest; threadError.value = ""; }
      else threadError.value = (e as { statusMessage?: string; message?: string }).statusMessage ?? (e as Error).message;
    }
  }

  // Une commande du courrier au cœur (le BFF répond toujours par un reçu). Le courrier est relu ensuite, réussie ou non.
  async function send(command: ReleaseCommand, thread?: string): Promise<Receipt> {
    busy.value = true;
    try {
      const receipt = (await $fetch<Receipt>("/api/command", { method: "POST", body: command, headers: { "X-Guildery": "1" }, ignoreResponseError: true })) as Receipt;
      await Promise.all([refresh(), thread ? loadThread(thread) : Promise.resolve()]);
      return receipt;
    } catch (e) {
      return { ok: false, error: { code: "unavailable", message: (e as Error).message } };
    } finally { busy.value = false; }
  }
  const said = (r: Receipt) => (r.ok ? "" : refusal(r.error));

  return { view, available, can, waiting, error, threads, threadError, busy, refresh, loadThread, send, said, gw };
}
