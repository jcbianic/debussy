import type { Tongue } from "../../../../app/utils/format.ts";

export function aboutMessage(text: string, state: { id: string; label: string } | null, { t }: Pick<Tongue, "t">): string {
  return state ? `${t("board.talk.about", { label: state.label, id: state.id })} ${text}` : text;
}

export function markStateChips(root: ParentNode, ids: readonly string[]): void {
  for (const code of root.querySelectorAll("code:not([data-state-chip])")) {
    if (!ids.includes(code.textContent ?? "")) continue;
    code.setAttribute("data-state-chip", "");
    code.setAttribute("role", "button");
    code.setAttribute("tabindex", "0");
  }
}

export function stateOfChip(target: Element | null): string | null {
  const chip = target?.closest("[data-state-chip]");
  return chip ? (chip.textContent ?? "") : null;
}
