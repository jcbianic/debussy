// The rule of `<UIcon>` (components/UIcon.ts), the console's in place of Nuxt UI's: a `<span>`, drawn by one function. Nuxt UI's is three stateful components an icon,
// and a board of 120 cards draws 800 icons. An icon the build's sheet draws (`known`, modules/icons) needs only its class; any other name is Nuxt UI's, which fetches it.
import { h, type Component, type FunctionalComponent } from "vue";

const OURS = /^i-(lucide|debussy)-(.+)$/;

/** The icon that draws `known` names by their class alone, and the others by `full`, Nuxt UI's. */
export function plainIcon(full: Component, known: ReadonlySet<string>): FunctionalComponent<{ name: string }> {
  const Icon: FunctionalComponent<{ name: string }> = ({ name }) => {
    const own = typeof name === "string" ? OURS.exec(name) : null;
    return own && known.has(`${own[1]}:${own[2]}`) ? h("span", { "aria-hidden": "true", class: ["iconify", "iconify--sheet", `i-${own[1]}:${own[2]}`] }) : h(full, { name });
  };
  Icon.props = { name: { type: null as unknown as StringConstructor, required: true } };
  Icon.displayName = "UIcon";
  return Icon;
}
