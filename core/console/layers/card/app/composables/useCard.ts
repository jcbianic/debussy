// An open card: its read (read again and again) and its acts (change its state, archive it, unarchive it, decide, answer a question,
// write to its journal, tell its orchestrator). The detail page speaks to the gateway only through here.
import type { CardAnswer, CardChoice } from "../utils/cards";
import { emptyCardWrite } from "../utils/cards";

export function useCard(id: Ref<string>) {
  const api = useCardsApi();
  const asyncData = useAsyncData(() => `card-${id.value}`, () => api.detail(id.value), { watch: [id] });
  const { data, refresh, error } = asyncData;
  usePolling(() => (isNotFound(error.value) ? Promise.resolve() : refresh()));   // what does not exist is not asked for again

  const { busy, failure, run } = useAct();
  /** Returns true when the state is changed. */
  const setState = (to: string) => run(async () => { await api.setState(id.value, to); await refresh(); });
  /** Archived, the page leads back to where the card is seen: its board, or the cards. */
  const archive = () => run(async () => { const home = data.value ? cardHome(data.value.card) : CARDS_LIST; await api.archive(id.value); await navigateTo(home); });
  /** Unarchived, the card stays on its page, which shows it back: its state may change again. */
  const unarchive = () => run(async () => { await api.unarchive(id.value); await refresh(); });

  const deciding = useAct();
  const decide = (choice: CardChoice) => deciding.run(async () => { await api.decide(id.value, choice); await refresh(); });
  const answering = useAct();
  const answer = (a: CardAnswer) => answering.run(async () => { await api.answer(id.value, a); await refresh(); });
  const telling = useAct();
  const message = ref("");
  const tell = () => telling.run(async () => { await api.tell(id.value, message.value); message.value = ""; await refresh(); });

  const writing = useAct();
  const line = ref(emptyCardWrite());
  const write = () => writing.run(async () => {
    const kind = line.value.kind || data.value?.writable[0]?.id || "";
    await api.write(id.value, { kind, text: line.value.text });
    line.value = emptyCardWrite();
    await refresh();
  });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, data, error, busy, failure, setState, archive, unarchive, deciding, decide, answering, answer, telling, message, tell, writing, line, write };
}
