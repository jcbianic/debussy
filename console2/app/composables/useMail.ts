import type { Receipt } from "@contract";
import type { MailThreadView, MailView } from "../../contract-guildery/mail";
import type { ReleaseCommand, ReleaseCommandKind } from "../../contract-guildery/releases";
import { PENDING_PREFIX, waitingAsks, withPendingMessage, withPendingReply, withPendingRow, withRedo, withoutPendingMessage, withoutPendingReply, withoutPendingRow } from "~/utils/mail";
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
  const bus = useCommand("mail");
  const busy = computed(() => bus.state.busy.value.mail === true);

  const available = computed(() => gw.live.value && served.value);
  const can = (kind: ReleaseCommandKind) => available.value && (view.value?.commands ?? []).includes(kind);
  const waiting = computed(() => waitingAsks(view.value?.asks.open ?? []));

  async function refresh() {
    if (!gw.live.value) return;
    try { view.value = await gw.get<MailView>("/api/mail"); served.value = true; error.value = ""; }
    catch (e) {
      if (httpStatus(e) === 404) served.value = false;
      else error.value = httpMessage(e);
    }
  }

  async function loadThread(id: string) {
    if (!gw.live.value || !id) return;
    try { threads.value = { ...threads.value, [id]: await gw.get<MailThreadView>(`/api/mail/thread/${encodeURIComponent(id)}`) }; threadError.value = ""; }
    catch (e) {
      // 404 : une conversation à venir (aucun message encore) n'est pas une panne.
      if (httpStatus(e) === 404) { const { [id]: _gone, ...rest } = threads.value; threads.value = rest; threadError.value = ""; }
      else threadError.value = httpMessage(e);
    }
  }

  // Ce que l'écran montre au geste, avant le cœur (principe optimiste, MAPPING § 27) : le message dans son fil, la décision « envoyée »,
  // la relecture demandée. Le bus le retire au refus, ou une fois le courrier relu ; chaque retrait ne défait que ce qui porte sa marque.
  let seq = 0;
  function optimisticFor(command: ReleaseCommand, thread?: string): (() => (receipt?: Receipt) => void) | undefined {
    const marker = `${PENDING_PREFIX}${Date.now()}-${++seq}`;
    const nowIso = () => new Date().toISOString();
    if (command.kind === "mail-send") {
      const id = command.thread ?? thread;
      if (!id) return undefined;
      return () => {
        threads.value = withPendingMessage(threads.value, id, command.to, command.text, marker, nowIso());
        if (view.value) view.value = withPendingRow(view.value, { id, agent: command.to, title: id }, nowIso());
        return () => {
          threads.value = withoutPendingMessage(threads.value, id, marker);
          if (view.value) view.value = withoutPendingRow(view.value, id);
        };
      };
    }
    if (command.kind === "ask-answer") {
      const { key } = command;
      return () => {
        if (view.value) view.value = withPendingReply(view.value, key, command.note || command.choice, marker);
        return () => { if (view.value) view.value = withoutPendingReply(view.value, key, marker); };
      };
    }
    if (command.kind === "ask-brief") {
      const { key } = command;
      return () => {
        if (view.value) view.value = withRedo(view.value, key, true);
        // Seul un refus défait la demande : sur un succès, la relecture du cœur fait foi.
        return (receipt) => { if (receipt && !receipt.ok && view.value) view.value = withRedo(view.value, key, false); };
      };
    }
    return undefined;
  }

  // Une commande du courrier au cœur (le BFF répond toujours par un reçu). L'effet est montré d'abord ; le courrier est relu ensuite, réussie ou non.
  async function send(command: ReleaseCommand, thread?: string): Promise<Receipt> {
    const { kind, ...payload } = command;
    const optimistic = optimisticFor(command, thread);
    return (await bus.run(kind, payload, { key: "mail", ...(optimistic ? { optimistic } : {}), refresh: () => Promise.all([refresh(), thread ? loadThread(thread) : Promise.resolve()]) })) as Receipt;
  }
  const said = (r: Receipt) => (r.ok ? "" : refusal(r.error));

  return { view, available, can, waiting, error, threads, threadError, busy, refresh, loadThread, send, said, gw };
}
