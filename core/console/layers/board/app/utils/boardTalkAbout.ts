// What ties a board steward's conversation to the workflow's drawing: the message about the state chosen, and the states the steward names, which become chips to click.
// Pure over the DOM it is given. Without Vue or Nuxt: tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";

/** What is typed, said to be about a state (its label and its id) ahead of it; about none, as it is. */
export function aboutMessage(text: string, state: { id: string; label: string } | null, { t }: Pick<Tongue, "t">): string {
  return state ? `${t("board.talk.about", { label: state.label, id: state.id })} ${text}` : text;
}

/** In what the steward wrote, a `<code>` that is the id of a state of the board becomes a chip to press (marked once). */
export function markStateChips(root: ParentNode, ids: readonly string[]): void {
  for (const code of root.querySelectorAll("code:not([data-state-chip])")) {
    if (!ids.includes(code.textContent ?? "")) continue;
    code.setAttribute("data-state-chip", "");
    code.setAttribute("role", "button");
    code.setAttribute("tabindex", "0");
  }
}

/** The state a chip stands for, from what was pressed (an element within it); null when it is no chip. */
export function stateOfChip(target: Element | null): string | null {
  const chip = target?.closest("[data-state-chip]");
  return chip ? (chip.textContent ?? "") : null;
}
