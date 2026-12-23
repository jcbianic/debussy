// `<UButton>`, the console's in place of Nuxt UI's: a `<button>`, or an `<a>` when it leads somewhere, drawn by one function. Nuxt UI's is five stateful components a button, and a card
// draws 33. Its classes are Nuxt UI's, said by the same theme, once for each way a button is asked for. What the console asks of no button (an avatar, `ui`, `leading-icon`…) is not
// drawn, and the types refuse it. UButton.test.ts draws the two side by side.
import { h, type AnchorHTMLAttributes, type ButtonHTMLAttributes, type FunctionalComponent } from "vue";
import type { ButtonProps } from "@nuxt/ui/components/Button.vue";
import { tv } from "@nuxt/ui/utils/tv";
import config from "#build/app.config";
import theme from "#build/ui/button";
import { pageLink } from "../utils/link.ts";
import UIcon from "./UIcon.ts";

type Asked = Pick<ButtonProps, "label" | "color" | "variant" | "size" | "block" | "square" | "icon" | "trailing" | "trailingIcon" | "loading" | "disabled" | "type" | "to" | "href" | "target" | "rel" | "class" | "onClick">;
type Refused = Exclude<keyof ButtonProps, keyof Asked | keyof ButtonHTMLAttributes | keyof AnchorHTMLAttributes>;
type Props = Asked & { [K in Refused]?: never };

const look = tv({ extend: theme, ...config.ui.button });
const spinner = config.ui.icons.loading;
const said = new Map<string, { base: string; leadingIcon: string; label: string; trailingIcon: string }>();

function classes({ color, variant, size, block, loading, class: own }: Props, square: boolean, leading: boolean, trailing: boolean) {
  const way = [color, variant, size, block, loading, square, leading, trailing, own].join("|");
  let of = said.get(way);
  if (!of) {
    const [ui, off] = [look({ color, variant, size, block, loading, square, leading, trailing }), { active: false }];
    said.set(way, of = { base: ui.base({ class: own, ...off }), leadingIcon: ui.leadingIcon(off), label: ui.label(off), trailingIcon: ui.trailingIcon(off) });
  }
  return of;
}

const held = (e: Event) => { e.stopPropagation(); e.preventDefault(); };

const UButton: FunctionalComponent<Props> = (props, { slots }) => {
  const { label, icon, loading, trailing, trailingIcon, onClick, target } = props;
  const before = !!(icon || loading) && !trailing;
  const after = (!!(icon || loading) && !!trailing) || (!!trailingIcon && trailing !== false);
  const of = classes(props, !!props.square || (!slots.default && !label), before, after);
  const inner = [
    before && h(UIcon, { name: loading ? spinner : icon, "data-slot": "leadingIcon", class: of.leadingIcon }),
    ...slots.default?.() ?? [label != null && h("span", { "data-slot": "label", class: of.label }, label)],
    after && h(UIcon, { name: loading && !before ? spinner : trailingIcon || icon, "data-slot": "trailingIcon", class: of.trailingIcon }),
  ].filter(Boolean);
  const off = !!(props.disabled || loading), to = props.to ?? props.href;
  if (!to) return h("button", { type: props.type ?? "button", disabled: off, "data-slot": "base", class: of.base, onClick: off ? held : onClick }, inner);
  const page = target && target !== "_self" ? null : pageLink(useRouter(), to);
  const link = { target, rel: props.rel ?? (page ? null : "noopener noreferrer"), "data-slot": "base", class: of.base };
  if (off) return h("a", { ...link, "aria-disabled": "true", role: "link", tabindex: -1, onClick: held }, inner);
  return h("a", { ...link, href: page?.href ?? String(to), onClick: [onClick, page?.onClick].flat().filter(Boolean) }, inner);
};
UButton.props = {
  label: String, color: String, variant: String, size: String, block: Boolean, square: Boolean, icon: null, trailing: { type: Boolean, default: undefined }, trailingIcon: null, loading: Boolean, disabled: Boolean,
  type: String, to: null, href: null, target: String, rel: String, class: null, onClick: [Function, Array],
} as unknown as (typeof UButton)["props"];
UButton.displayName = "UButton";

export default UButton;
