// Which lot's conversation is open beside the board (card 637): one at a time. `lot` keeps its value once closed, so the drawer keeps its title while it slides out;
// `shown` is empty then. `opener` is the button that was clicked, which takes the focus back: a step with `[` or `]` does not move it, and does not take the focus into the field.
import { boardLotTalkId } from "../utils/boardLots";
import { useBoardDockedTalk } from "./useBoardDockedTalk";

export function useBoardLotPanel(lots: () => readonly { name: string }[]) {
  const open = ref(false);
  const lot = ref("");
  const opener = ref("");
  const autofocus = ref(false);
  const { docked } = useBoardDockedTalk(open);
  const shown = computed(() => (open.value ? lot.value : ""));
  const close = () => { open.value = false; };
  const toggle = (name: string) => {
    opener.value = boardLotTalkId(name);
    if (shown.value === name) return close();
    lot.value = name;
    autofocus.value = true;
    open.value = true;
  };
  const walk = (by: number) => {
    const names = lots().map((l) => l.name);
    autofocus.value = false;
    lot.value = names[(names.indexOf(lot.value) + by + names.length) % names.length]!;
  };
  const step = computed(() => (open.value && lots().length > 1 ? walk : undefined));
  return { open, lot, shown, opener, autofocus, docked, toggle, close, step };
}
