// Pure (ADR 0086, D2 and D5). The only thing read of a field is whether it is empty: never the text, never its length.

export type UsageDraft = {
  type: "draft"; page: string; surface: string; outcome: "sent" | "abandoned"; reword: "none" | "asked" | "accepted";
  first_ms: number; active_ms: number; files: number;
};
export type DraftField = { el: object; surface: string; form: object | null; page: string; empty: () => boolean };
type Open = { field: DraftField; first: number; last: number; active: number; reword: 0 | 1 | 2; order: number };

export const TYPING_GAP_MS = 5_000;   // a pause longer than this between two keystrokes adds nothing to the typing time
const DAY_MS = 86_400_000;
const REWORD = { "reword-asked": 1, "reword-accepted": 2 } as const;
const WORDS = ["none", "asked", "accepted"] as const;
const whole = (ms: number) => Math.min(Math.max(Math.round(ms), 0), DAY_MS);

/** A text field under a `[data-surface]` whose name is a word; the Composer's own form tells its sending itself, with the files. */
export function usageDraftField(target: EventTarget | null, page: string): DraftField | null {
  const el = target as (Element & { value?: unknown; type?: string }) | null;
  if (!el || typeof el.closest !== "function" || typeof el.value !== "string") return null;
  const tag = el.tagName.toLowerCase();
  if (tag !== "textarea" && !(tag === "input" && ["text", "search", "url", "email", ""].includes((el.type ?? "").toLowerCase()))) return null;
  const surface = el.closest("[data-surface]")?.getAttribute("data-surface") ?? "";
  if (!/^[a-z][a-z0-9-]{0,63}$/.test(surface)) return null;
  const form = el.closest("form");
  return { el, surface, page, form: form && !form.hasAttribute("data-surface") ? form : null, empty: () => (el.value as string) === "" };
}

export function usageDrafts(emit: (draft: UsageDraft) => void) {
  const open = new Map<object, Open>();
  const since = new Map<object, number>();   // from when a field's first keystroke is counted: its focus, or its last draft's end
  let order = 0;

  const close = (o: Open, outcome: UsageDraft["outcome"], files: number) => {
    open.delete(o.field.el);
    emit({
      type: "draft", page: o.field.page, surface: o.field.surface, outcome, reword: WORDS[o.reword],
      first_ms: whole(o.first), active_ms: whole(o.active), files: Math.min(Math.max(files, 0), 20),
    });
  };
  const emptied = () => { for (const o of [...open.values()]) if (o.field.empty()) close(o, "sent", 0); };
  const latest = (surface: string) => [...open.values()].filter((o) => o.field.surface === surface).sort((a, b) => b.order - a.order)[0];

  return {
    focus(el: object, at: number) { emptied(); since.set(el, at); },
    input(field: DraftField, at: number) {
      let o = open.get(field.el);
      if (!o) {
        if (field.empty()) return;
        o = { field, first: at - (since.get(field.el) ?? at), last: at, active: 0, reword: 0, order: order++ };
        open.set(field.el, o);
      } else {
        if (at - o.last < TYPING_GAP_MS) o.active += at - o.last;
        o.last = at;
      }
      if (field.empty()) { since.set(field.el, at); close(o, "abandoned", 0); }
    },
    compose(surface: string, outcome: "sent" | "reword-asked" | "reword-accepted", files: number, at: number) {
      const o = latest(surface);
      if (!o) return;
      if (outcome === "sent") { since.set(o.field.el, at); close(o, "sent", files); }
      else o.reword = Math.max(o.reword, REWORD[outcome]) as 1 | 2;
    },
    submit(form: object) { for (const o of [...open.values()]) if (o.field.form === form) close(o, "sent", 0); },
    check() { emptied(); },
    /** The page ends: what the page emptied was sent, the rest was abandoned. */
    end() { emptied(); for (const o of [...open.values()]) close(o, "abandoned", 0); },
  };
}
