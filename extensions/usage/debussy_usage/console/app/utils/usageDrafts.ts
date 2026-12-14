// How the usage layer follows a draft, pure (ADR 0086, D2 and D5): one per field written under a `[data-surface]`, opened at its first
// keystroke, closed with an issue. The only thing it reads of a field is whether it is empty: never the text, never its length.

export type UsageDraft = {
  type: "draft"; page: string; surface: string; outcome: "sent" | "abandoned"; reword: "none" | "asked" | "accepted";
  first_ms: number; active_ms: number; files: number;
};
/** A field being written in: its element (the key), the surface it is under, its form (none when the Composer speaks for it), the page
 * it is on; `gone` once the page took the field away. */
export type DraftField = { el: object; surface: string; form: object | null; page: string; empty: () => boolean; gone: () => boolean };
type Open = { field: DraftField; first: number; last: number; active: number; reword: 0 | 1 | 2; order: number };

export const TYPING_GAP_MS = 5_000;   // a pause longer than this between two keystrokes adds nothing to the typing time
const DAY_MS = 86_400_000;
const REWORD = { "reword-asked": 1, "reword-accepted": 2 } as const;
const WORDS = ["none", "asked", "accepted"] as const;
const whole = (ms: number) => Math.min(Math.max(Math.round(ms), 0), DAY_MS);

/** The field `target` is, if it is a text field under a `[data-surface]` whose name is a word: the surface, and its form unless that
 * form is the Composer's own (it tells its sending itself, with the files). */
export function usageDraftField(target: EventTarget | null, page: string): DraftField | null {
  const el = target as (Element & { value?: unknown; type?: string }) | null;
  if (!el || typeof el.closest !== "function" || typeof el.value !== "string") return null;
  const tag = el.tagName.toLowerCase();
  if (tag !== "textarea" && !(tag === "input" && ["text", "search", "url", "email", ""].includes((el.type ?? "").toLowerCase()))) return null;
  const surface = el.closest("[data-surface]")?.getAttribute("data-surface") ?? "";
  if (!/^[a-z][a-z0-9-]{0,63}$/.test(surface)) return null;
  const form = el.closest("form");
  return { el, surface, page, form: form && !form.hasAttribute("data-surface") ? form : null, empty: () => (el.value as string) === "", gone: () => !el.isConnected };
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
  const emptied = () => { for (const o of [...open.values()]) if (o.field.empty()) close(o, "sent", 0); };   // the page cleared it: a send
  const latest = (surface: string) => [...open.values()].filter((o) => o.field.surface === surface).sort((a, b) => b.order - a.order)[0];

  return {
    /** A field takes the focus; the drafts the page emptied meanwhile are sent. */
    focus(el: object, at: number) { emptied(); since.set(el, at); },
    /** A keystroke in `field`: it opens the draft, or goes on with it; one that leaves the field empty abandons it. */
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
    /** What the console says: the draft of that surface was sent (with `files`), or rewording was asked or accepted. A send of
     * several steps (a questionnaire) took its earlier fields away with their text: the drafts of the surface whose field is gone
     * left with it. */
    compose(surface: string, outcome: "sent" | "reword-asked" | "reword-accepted", files: number, at: number) {
      const o = latest(surface);
      if (!o) return;
      if (outcome === "sent") {
        since.set(o.field.el, at); close(o, "sent", files);
        for (const other of [...open.values()]) if (other.field.surface === surface && other.field.gone()) close(other, "sent", 0);
      }
      else o.reword = Math.max(o.reword, REWORD[outcome]) as 1 | 2;
    },
    /** A form is submitted: the drafts of its fields are sent. */
    submit(form: object) { for (const o of [...open.values()]) if (o.field.form === form) close(o, "sent", 0); },
    /** Look for the fields the page emptied. */
    check() { emptied(); },
    /** The page ends: what the page emptied was sent, the rest was abandoned. */
    end() { emptied(); for (const o of [...open.values()]) close(o, "abandoned", 0); },
  };
}
