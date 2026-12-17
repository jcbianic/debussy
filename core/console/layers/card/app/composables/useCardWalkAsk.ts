// A question put to an agent from the walkthrough's panel (card 548): the panel is the conversation of the card with an agent (`Cards.converse`), nothing of the review. The agent asked is the
// last one chosen (a cookie, `card-walk-ask-agent`), else the architect, else the first of those that intervened (read from the card's own read, `card-<n>`: no request more); the thread
// of each agent, once begun from here, is kept for the tab (`useState`), so that the panel finds it again when closed and opened.
import { cardWalkAddress, cardWalkAskAgent, cardWalkQuestion, type CardWalkTarget } from "../utils/cardWalkthrough";
import type { CardDetail } from "../utils/cards";

export function useCardWalkAsk(card: () => string) {
  const api = useCardsApi();
  const tongue = useTongue();
  const read = useNuxtData<CardDetail>(`card-${card()}`).data;
  const agents = computed(() => (read.value?.agents ?? []).filter((a) => a.id));
  const chosen = usePref<string>("card-walk-ask-agent", "");
  const kept = computed(() => !!chosen.value && agents.value.some((a) => a.id === chosen.value));   // a choice no longer among the agents is not said kept
  const agent = computed(() => cardWalkAskAgent(agents.value, chosen.value));
  const choose = (id: string) => { chosen.value = id; };
  const sessions = useState<Record<string, string>>(`card-walk-ask-${card()}`, () => ({}));
  const session = computed(() => sessions.value[agent.value] ?? "");
  const opened = ref(false);
  const prefill = ref("");
  const act = useAct();
  const refused = ref("");   // the place of the field the last refusal came from, so that no other field says it
  /** Puts the question to the agent chosen, with the rule of a question; the thread it begins is the agent's for this card. */
  const send = async (text: string) => {
    const told = await api.talkAbout(card(), agent.value, cardWalkQuestion(text, tongue.value));
    sessions.value = { ...sessions.value, [agent.value]: told.session };
  };
  /** Opens the panel on a step or its explanation, the field begun with the address. */
  const open = (target: CardWalkTarget) => { prefill.value = `${cardWalkAddress(target, tongue.value)} : `; opened.value = true; };
  /** A question put at once from a field of its own (`text`, with the target's address), or, the field empty, the panel opened on the address alone. True once the question is sent or the panel open; a refusal is `failure`, and the field stays as it is. */
  const ask = async (target: CardWalkTarget, text: string): Promise<boolean> => {
    if (!text.trim()) { open(target); return true; }
    if (act.busy.value) return false;   // a question is going: a second click sends no second one
    if (!(await act.run(() => send(`${cardWalkAddress(target, tongue.value)} : ${text.trim()}`)))) { refused.value = cardWalkAddress(target, tongue.value); return false; }
    prefill.value = ""; opened.value = true;
    return true;
  };
  /** The refusal is forgotten: its field closed. */
  const forget = () => { act.failure.value = ""; refused.value = ""; };
  const close = () => { opened.value = false; prefill.value = ""; };
  return { agents, agent, choose, kept, session, opened, prefill, open, close, send, ask, busy: act.busy, refusal: (target: CardWalkTarget) => (refused.value === cardWalkAddress(target, tongue.value) ? act.failure.value : ""), forget };
}
