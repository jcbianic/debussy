// La supervision (SUP-12, extension Guildery) : GET /api/supervision relu toutes les 30 s tant que l'onglet est visible (usePoll), jamais
// gardée en local ; un message au superviseur part par POST /api/supervision/message, puis la vue est relue. Rien n'est simulé : sans cœur,
// ou sur un cœur qui ne la sert pas, la page le dit. `now` avance avec chaque lecture : les âges se calculent de lui (utils/supervision.ts).
import type { SupervisionMessageReceipt, SupervisionView } from "../../contract-guildery/supervision";

export function useSupervision(opts: { poll?: boolean } = {}) {
  const gw = useGateway();
  const view = useState<SupervisionView | null>("supervision-view", () => null);
  const error = useState("supervision-error", () => "");
  const now = useState("supervision-now", () => Date.now());
  const sending = ref(false);
  const live = computed(() => gw.live.value);

  async function read() {
    if (!live.value) return;
    try {
      view.value = await gw.get<SupervisionView>("/api/supervision");
      now.value = Date.now();
      error.value = "";
    } catch (e) {
      error.value = httpMessage(e);
    }
  }

  // Le reçu du cœur revient tel quel, un refus aussi (409 sous NO_IMPROVE, 400 pour un destinataire inconnu) ; la vue est relue.
  async function send(to: string, text: string): Promise<SupervisionMessageReceipt> {
    sending.value = true;
    try {
      const r = await $fetch<SupervisionMessageReceipt>("/api/supervision/message", { method: "POST", body: { to, text }, headers: { "X-Guildery": "1" }, ignoreResponseError: true });
      await read();
      return r;
    } catch (e) {
      return { ok: false, error: { code: "unavailable", message: (e as Error).message } };
    } finally {
      sending.value = false;
    }
  }

  if (opts.poll !== false) usePoll(read, SUPERVISION_POLL_MS);
  return { view, error, now, live, sending, read, send };
}
