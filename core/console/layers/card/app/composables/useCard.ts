// An open card: its read (read again and again) and its acts (change its state, its type or its title, archive it, unarchive it, decide,
// ask for artifacts for a step ahead, answer a questionnaire (all its answers in one send), answer a line that waits, comment a capture, write to its journal, tell its orchestrator).
// The detail page speaks to the gateway only through here.
import type { CardAnswer, CardAnswers, CardChoice, CardComment, CardPrototypeMessage, CardReply } from "../utils/cards";
import { CARD_PROTOTYPE_NOTE, emptyCardWrite } from "../utils/cards";
import type { Schemas } from "~/utils/gateway.gen";

export function useCard(id: Ref<string>) {
  const api = useCardsApi();
  const { ready, data, refresh, error } = usePolledRead(() => `card-${id.value}`, () => api.detail(id.value), { watch: [id] });

  const { busy, failure, run } = useAct();
  /** Returns true when the state is changed. */
  const setState = (to: string) => run(async () => { await api.setState(id.value, to); await refresh(); });
  /** Returns true when the type is changed; otherwise its board's refusal is in `failure`. */
  const setType = (to: string) => run(async () => { await api.setType(id.value, to); await refresh(); });
  const renaming = useAct();
  /** Returns true when the title is changed; otherwise the domain's why is in `renaming.failure`. */
  const rename = (title: string) => renaming.run(async () => { await api.rename(id.value, title); await refresh(); });
  /** Archived, the page leads back to where the card is seen: its board, or the cards. */
  const archive = () => run(async () => { const home = data.value ? cardHome(data.value.card) : CARDS_LIST; await api.archive(id.value); await navigateTo(home); });
  /** Unarchived, the card stays on its page, which shows it back: its state may change again. */
  const unarchive = () => run(async () => { await api.unarchive(id.value); await refresh(); });

  const deciding = useAct();
  const decide = (choice: CardChoice) => deciding.run(async () => { await api.decide(id.value, choice); await refresh(); });
  const asking = useAct();
  const demand = (ask: Schemas["Ask"]) => asking.run(async () => { await api.demand(id.value, ask); await refresh(); });
  const answering = useAct();
  const answer = (a: CardAnswer | CardAnswer[] | CardAnswers) => answering.run(async () => { await api.answer(id.value, a); await refresh(); });
  const prototyping = useAct();
  /** What a prototype proposed, sent once the Director confirmed it: a choice is an answer to the questionnaire it names, a note a line of
   *  the journal; the core refuses what the questionnaire or the board does not know, and its why is in `prototyping.failure`. */
  const prototyped = (m: CardPrototypeMessage) => prototyping.run(async () => {
    if (m.type === "choice") await api.answer(id.value, { artifact: m.artifact, question: m.question, option: m.option, note: m.note ?? "" });
    else await api.write(id.value, { kind: CARD_PROTOTYPE_NOTE, text: m.text });
    await refresh();
  });
  const commenting = useAct();
  /** Feedback on captures, one or a batch (all or none), told once to the orchestrator. */
  const comment = (c: CardComment | CardComment[]) => commenting.run(async () => { await api.comment(id.value, c); await refresh(); });
  const replying = useAct();
  /** The line it answers is named by its place; once written, it no longer waits. */
  const reply = (r: CardReply) => replying.run(async () => { await api.write(id.value, r); await refresh(); });
  const telling = useAct();
  const message = ref("");
  const files = ref<File[]>([]);
  const tell = () => telling.run(async () => {
    await api.tell(id.value, message.value, await Promise.all(files.value.map(toUpload)));
    message.value = ""; files.value = [];
    await refresh();
  });

  const talking = useAct();
  const talked = ref("");   // the agent whose conversation about this card the Director has begun (the rail then leads to it)
  /** A conversation with an agent that intervened, the card in its context: true once begun. */
  const talk = (say: { agent: string; text: string }) => talking.run(async () => { await api.talkAbout(id.value, say.agent, say.text); talked.value = say.agent; });
  watch(id, () => { talked.value = ""; });

  const writing = useAct();
  const line = ref(emptyCardWrite());
  const write = () => writing.run(async () => {
    const kind = line.value.kind || data.value?.writable[0]?.id || "";
    await api.write(id.value, { kind, text: line.value.text });
    line.value = emptyCardWrite();
    await refresh();
  });

  return { talking, talked, talk, ready, data, error, refresh, busy, failure, setState, setType, renaming, rename, archive, unarchive, deciding, decide, asking, demand, answering, answer, prototyping, prototyped, replying, reply, commenting, comment, telling, message, files, tell, writing, line, write };
}
