// Which of an owner's conversations is shown, and who a message from its panel is for: take one (`pick`), begin another (`begin`), show the one a first message made born (`born`),
// go back to the default (`reset`). Written once here for every owner that talks to an agent (the agent's page, a board's recruit, the plan's): it lives with the owner, not in the
// pane, for the slideover unmounts its content on closing and a recruit's panel on each tab, and the conversation chosen must outlive them. No effect: it reads nothing, sends nothing.
/** A conversation as the choice needs it: its name, whether it is archived, the session it runs on. */
interface Choosable { name: string; archived?: boolean; current?: unknown }
/** `conversations`: the owner's, newest first; `byDefault`: the one shown until another is picked (absent: the newest not archived). */
export function useSessionChoice<C extends Choosable>(conversations: MaybeRefOrGetter<C[]>, byDefault?: MaybeRefOrGetter<C | null | undefined>) {
  const picked = ref("");   // a conversation's name; "": the default
  const fresh = ref(false);   // a new conversation being begun
  const fallback = computed(() => (byDefault ? toValue(byDefault) : toValue(conversations).find((c) => !c.archived)) ?? null);
  /** The session shown (null: a new conversation, or none yet). */
  const session = computed<C["current"] | null>(() => (fresh.value ? null : picked.value ? toValue(conversations).find((c) => c.name === picked.value)?.current ?? null : fallback.value?.current ?? null));
  /** The name of the conversation shown ("": a new one, or none yet). */
  const selected = computed(() => (fresh.value ? "" : picked.value || fallback.value?.name || ""));
  /** Who a message is for: the one picked, a new one, or (empty) the default. */
  const target = computed<{ conversation?: string; new?: boolean }>(() => (fresh.value ? { new: true } : picked.value ? { conversation: picked.value } : {}));
  const pick = (name: string) => { picked.value = name; fresh.value = false; };
  const begin = () => { fresh.value = true; };
  const reset = () => { picked.value = ""; fresh.value = false; };
  /** Once the conversations are read again after a message: a conversation just born is the one shown. */
  const born = () => { if (fresh.value) { picked.value = toValue(conversations)[0]?.name ?? ""; fresh.value = false; } };
  return { picked, fresh, session, selected, target, pick, begin, reset, born };
}
