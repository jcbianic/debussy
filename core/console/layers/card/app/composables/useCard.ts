// An open card: its read and its acts. The detail page speaks to the gateway only through here; a card's state is never changed from it (its handler moves it).
import type { CardAnswer, CardAnswers, CardReply } from "../utils/cards";
import type { CardPrototypeMessage } from "../utils/cardPrototype";
import { CARD_PROTOTYPE_NOTE } from "../utils/cardPrototype";
import { emptyCardWrite } from "../utils/cards";
import type { Schemas } from "~/utils/gateway.gen";

export function useCard(id: Ref<string>) {
  const api = useCardsApi();
  // Drawn from what it read alone (`fresh`, as every reader of `card-<n>`): the page fixes on its first answer what the Director read (ADR 0102),
  // the tab and the version it opens on, which a kept answer of the page seen before would fix on the past.
  const { ready, data, refresh, error } = usePolledRead(...readOf(() => cardReads(api).detail(id.value)), { fresh: true });

  const { busy, failure, run } = useAct();
  const setType = (to: string) => run(async () => { await api.setType(id.value, to); await refresh(); });
  const renaming = useAct();
  const rename = (title: string) => renaming.run(async () => { await api.rename(id.value, title); await refresh(); });
  const lead = useLead();
  const archive = (reason: string) => run(async () => { const go = lead(), home = data.value ? cardHome(data.value.card) : CARDS_LIST; await api.archive(id.value, reason); await go(home); });
  const unarchive = () => run(async () => { await api.unarchive(id.value); await refresh(); });

  const { catchUp } = useCardDecide(() => id.value, () => data.value, refresh);
  /** An act of the Director's on this page that went through: what it wrote is read, so the decision that follows is not refused for it (ADR 0102). */
  const read = async (done: boolean) => { if (done) catchUp(); return done; };
  const asking = useAct();
  const demand = async (ask: Schemas["Ask"]) => read(await asking.run(async () => { await api.demand(id.value, ask); await refresh(); }));
  const answering = useAct();
  const answer = async (a: CardAnswer | CardAnswer[] | CardAnswers) => read(await answering.run(async () => { await api.answer(id.value, a); await refresh(); }));
  const prototyping = useAct();
  /** A choice is an answer to the questionnaire it names, a note a line of the journal; the core refuses what the questionnaire or the board does not know, and its why is in `prototyping.failure`. */
  const prototyped = async (m: CardPrototypeMessage) => read(await prototyping.run(async () => {
    if (m.type === "choice") await api.answer(id.value, { artifact: m.artifact, question: m.question, option: m.option, note: m.note ?? "" });
    else await api.write(id.value, { kind: CARD_PROTOTYPE_NOTE, text: m.text });
    await refresh();
  }));
  const replying = useAct();
  const telling = useAct();
  const message = ref("");
  const files = ref<File[]>([]);
  const reply = async (r: CardReply) => read(await replying.run(async () => {
    await sendDraft({ text: message, files }, (said, sent) => api.write(id.value, { ...r, text: said.trim(), ...(sent.length ? { files: sent } : {}) }));
    await refresh();
  }));
  const tell = () => telling.run(async () => {
    await sendDraft({ text: message, files }, async (said, sent) => api.tell(id.value, said, await Promise.all(sent.map(toUpload))));
    await refresh();
  });

  const talking = useAct();
  const talked = ref("");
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

  return { talking, talked, talk, ready, data, error, refresh, busy, failure, setType, renaming, rename, archive, unarchive, catchUp, asking, demand, answering, answer, prototyping, prototyped, replying, reply, telling, message, files, tell, writing, line, write };
}
