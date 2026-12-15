// An open card: its read (read again and again) and its acts (change its type or its title (never its state: its handler moves it), archive it, unarchive it, decide,
// ask for artifacts for a step ahead, answer a questionnaire (all its answers in one send), answer a line that waits, write to its journal, tell its handler).
// The detail page speaks to the gateway only through here.
import type { CardAnswer, CardAnswers, CardReply } from "../utils/cards";
import type { CardPrototypeMessage } from "../utils/cardPrototype";
import { CARD_PROTOTYPE_NOTE } from "../utils/cardPrototype";
import { emptyCardWrite } from "../utils/cards";
import type { Schemas } from "~/utils/gateway.gen";

export function useCard(id: Ref<string>) {
  const api = useCardsApi();
  // Drawn from what it read alone (`fresh`, as every reader of `card-<n>`): the page fixes on its first answer what the Director read (ADR 0102),
  // the tab and the version it opens on, which a kept answer of the page seen before would fix on the past.
  const { ready, data, refresh, error } = usePolledRead(() => `card-${id.value}`, () => api.detail(id.value), { watch: [id], fresh: true });

  const { busy, failure, run } = useAct();
  /** Returns true when the state is changed. */
  /** Returns true when the type is changed; otherwise its board's refusal is in `failure`. */
  const setType = (to: string) => run(async () => { await api.setType(id.value, to); await refresh(); });
  const renaming = useAct();
  /** Returns true when the title is changed; otherwise the domain's why is in `renaming.failure`. */
  const rename = (title: string) => renaming.run(async () => { await api.rename(id.value, title); await refresh(); });
  /** Archived, the page leads back to where the card is seen: its board, or the cards. */
  const archive = () => run(async () => { const home = data.value ? cardHome(data.value.card) : CARDS_LIST; await api.archive(id.value); await navigateTo(home); });
  /** Unarchived, the card stays on its page, which shows it back: its state may change again. */
  const unarchive = () => run(async () => { await api.unarchive(id.value); await refresh(); });

  const { deciding, decide, stale, catchUp, dismiss: dismissStale } = useCardDecide(() => id.value, () => data.value, refresh);
  /** An act of the Director's on this page that went through: what it wrote is read, so the decision that follows is not refused for it (ADR 0102). */
  const read = async (done: boolean) => { if (done) catchUp(); return done; };
  const asking = useAct();
  const demand = async (ask: Schemas["Ask"]) => read(await asking.run(async () => { await api.demand(id.value, ask); await refresh(); }));
  const answering = useAct();
  const answer = async (a: CardAnswer | CardAnswer[] | CardAnswers) => read(await answering.run(async () => { await api.answer(id.value, a); await refresh(); }));
  const prototyping = useAct();
  /** What a prototype proposed, sent once the Director confirmed it: a choice is an answer to the questionnaire it names, a note a line of
   *  the journal; the core refuses what the questionnaire or the board does not know, and its why is in `prototyping.failure`. */
  const prototyped = async (m: CardPrototypeMessage) => read(await prototyping.run(async () => {
    if (m.type === "choice") await api.answer(id.value, { artifact: m.artifact, question: m.question, option: m.option, note: m.note ?? "" });
    else await api.write(id.value, { kind: CARD_PROTOTYPE_NOTE, text: m.text });
    await refresh();
  }));
  const replying = useAct();
  const telling = useAct();
  const message = ref("");
  const files = ref<File[]>([]);
  /** The draft of the field, written as the answer to a line (named by its place); once written, the line no longer waits and the draft is empty. */
  const reply = async (r: CardReply) => read(await replying.run(async () => {
    await api.write(id.value, { ...r, text: message.value.trim(), ...(files.value.length ? { files: files.value } : {}) });
    message.value = ""; files.value = [];
    await refresh();
  }));
  const tell = () => telling.run(async () => {
    await api.tell(id.value, message.value, await Promise.all(files.value.map(toUpload)));
    message.value = ""; files.value = [];
    await refresh();
  });

  const talking = useAct();
  const talked = ref("");   // the agent whose conversation about this card the Director has begun (the rail then leads to it)
  /** A conversation with an agent that intervened, the card in its context: true once begun. */
  const talk = (say: { agent: string; text: string; files?: File[] }) => talking.run(async () => { await api.talkAbout(id.value, say.agent, say.text, await Promise.all((say.files ?? []).map(toUpload))); talked.value = say.agent; });
  watch(id, () => { talked.value = ""; });

  const writing = useAct();
  const line = ref(emptyCardWrite());
  const write = async () => read(await writing.run(async () => {
    const kind = line.value.kind || data.value?.writable[0]?.id || "";
    await api.write(id.value, { kind, text: line.value.text, files: line.value.files });
    line.value = emptyCardWrite();
    await refresh();
  }));

  return { talking, talked, talk, ready, data, error, refresh, busy, failure, setType, renaming, rename, archive, unarchive, deciding, decide, stale, catchUp, dismissStale, asking, demand, answering, answer, prototyping, prototyped, replying, reply, telling, message, files, tell, writing, line, write };
}
