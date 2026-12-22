// The rule of `<UIcon>` (components/UIcon.ts), the console's in place of Nuxt UI's: the same `<span>`, drawn by one function. Nuxt UI's is three
// stateful components an icon, and a board of 120 cards draws 800 icons: they were half of what a page hydrates. The first icon of a name in an
// app is still Nuxt UI's, which brings its CSS (at the server in the head, in the browser in a `<style>`); the next ones of that name need only
// the class that CSS names. A name of another collection than the console's own is always Nuxt UI's.
import { getCurrentInstance, h, type App, type Component, type FunctionalComponent } from "vue";

const OURS = /^i-(lucide|debussy)-(.+)$/;

/** The icon that draws `full`, Nuxt UI's, once a name and an app. */
export function sharedIcon(full: Component): FunctionalComponent<{ name: string }> {
  /* By app (one per request at the server), who draws each name in full: the uid of its first icon, which stays `full` when it is drawn again. */
  const firsts = new WeakMap<App, Map<string, number>>();
  const Icon: FunctionalComponent<{ name: string }> = ({ name }) => {
    const own = OURS.exec(name);
    const self = getCurrentInstance();
    if (!own || !self) return h(full, { name });
    const app = self.appContext.app;
    let first = firsts.get(app);
    if (!first) firsts.set(app, (first = new Map()));
    if (!first.has(name)) first.set(name, self.uid);
    return first.get(name) === self.uid ? h(full, { name }) : h("span", { "aria-hidden": "true", class: ["iconify", `i-${own[1]}:${own[2]}`] });
  };
  Icon.props = { name: { type: String, required: true } };
  Icon.displayName = "UIcon";
  return Icon;
}
