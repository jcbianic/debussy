// How the Director moves in a card's dag in full: the box the arrows chose (`last`; the box entered becomes it), what is new in the dag since it was seen (`fresh`,
// `useCardDagSeen`; entering a box takes its mark off), and the acts of the commands that move (the arrows follow the links, Enter enters), given only
// while no box is open, for a box open keeps the keys. The card's page and the artifact's page both call it; `box` is theirs.
export function useCardDagNav(nodes: () => readonly CardDagNode[], key: () => string, box: Ref<string>) {
  const seen = useCardDagSeen(key, nodes);
  const last = ref("");
  watch(key, () => { last.value = ""; });
  watch(box, (id) => { if (id) { last.value = id; seen.read(id); } });
  const way = (w: "need" | "unblock" | "prev" | "next") => () => { last.value = cardDagStep(nodes(), last.value, w); };
  const acts = () => (box.value || !nodes().length ? {} : {
    "card.dag.need": way("need"), "card.dag.unblock": way("unblock"), "card.dag.prev": way("prev"), "card.dag.after": way("next"),
    "card.dag.enter": last.value ? () => { box.value = last.value; } : undefined,
  });
  return { last, fresh: seen.fresh, acts };
}
