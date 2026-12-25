// What the reader does before the page is live. The server draws a page that the browser shows before it has run its scripts: for some tenths of a second, seconds on a phone, a button
// is seen and hears nothing. A script of the first byte (`earlyScript`, nuxt.config.ts) keeps his last press and what he types meanwhile, and the page answers them once it is live, and
// what he is on by then (`answerEarly`, plugins/early.client.ts). Tested by `pnpm test`.

type Field = HTMLInputElement | HTMLTextAreaElement;
declare global {
  interface Window { __early?: { pressed: MouseEvent | null; typed: Map<Field, string>; press: (e: MouseEvent) => void; type: (e: Event) => void } }
}

/** Written as text: it runs before any module. What the browser does by itself (it follows a link, gives a field the focus) is left to it. What only the page does is held: else the
 * browser would send the form of a button, or tick a box that the page then draws unticked. */
export const earlyScript = () =>
  `(function(){var early=window.__early={pressed:null,typed:new Map(),` +
  `press:function(e){var held=e.target.closest("button,input[type=checkbox],input[type=radio]");if(held)e.preventDefault();` +
  `early.pressed=held||!e.target.closest("a[href],input,textarea,select,label,summary")?e:null},` +
  `type:function(e){early.typed.set(e.target,e.target.value)}};` +
  `window.addEventListener("click",early.press,true);window.addEventListener("input",early.type,true)})()`;

/** Tells what has the focus, then what the pointer is on, that they are reached: nothing heard it when it happened, and what opens under a pointer or a key is made then. */
function reached(): void {
  const on = document.activeElement;
  if (on && on !== document.body) for (const type of ["focus", "focusin"]) on.dispatchEvent(new FocusEvent(type, { bubbles: type === "focusin" }));
  if (!window.matchMedia("(hover: hover)").matches) return;   // a finger rests on nothing
  const under = [...document.querySelectorAll(":hover")], by = { pointerType: "mouse" };
  under.at(-1)?.dispatchEvent(new PointerEvent("pointerover", { ...by, bubbles: true }));
  for (const each of under) each.dispatchEvent(new PointerEvent("pointerenter", by));
}

/** Gives each field what was typed in it, which hydration took away, tells what he is on, then presses again what was pressed last, if it is still there. */
export function answerEarly(): void {
  const early = window.__early;
  if (!early) return;
  delete window.__early;
  window.removeEventListener("click", early.press, true);
  window.removeEventListener("input", early.type, true);
  for (const [field, text] of early.typed) {
    if (!field.isConnected) continue;
    field.value = text;
    field.dispatchEvent(new Event("input", { bubbles: true }));
  }
  reached();
  const on = early.pressed?.target as Element | null | undefined;
  if (on?.isConnected) on.dispatchEvent(new MouseEvent("click", early.pressed!));
}
