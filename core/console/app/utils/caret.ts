// Where a character of a text area is drawn, in pixels from the area's top left corner: a hidden copy of the area (same font, same
// width, same wrapping) is filled with the text up to that character and the position of its end is read. For a dropdown that opens
// under a word being typed. Needs a browser (layout): tested by the e2e.
const COPIED = [
  "boxSizing", "width", "borderTopWidth", "borderRightWidth", "borderBottomWidth", "borderLeftWidth", "paddingTop", "paddingRight", "paddingBottom",
  "paddingLeft", "fontStyle", "fontVariant", "fontWeight", "fontStretch", "fontSize", "fontFamily", "lineHeight", "letterSpacing", "textTransform",
  "textIndent", "tabSize",
] as const;

/** The position of the character at `index` of `area`'s text, and the height of its line, scrolling of the area taken in. */
export function caretPoint(area: HTMLTextAreaElement, index: number): { left: number; top: number; height: number } {
  const mirror = document.createElement("div");
  const style = getComputedStyle(area);
  for (const key of COPIED) mirror.style[key] = style[key];
  Object.assign(mirror.style, { position: "absolute", visibility: "hidden", top: "0", left: "-9999px", whiteSpace: "pre-wrap", overflowWrap: "break-word" });
  mirror.textContent = area.value.slice(0, index);
  const mark = document.createElement("span");
  mark.textContent = "​";   // a zero-width space: the line has a height even at its start
  mirror.append(mark);
  document.body.append(mirror);
  const point = { left: mark.offsetLeft, top: mark.offsetTop - area.scrollTop, height: mark.offsetHeight || parseFloat(style.lineHeight) || 20 };
  mirror.remove();
  return point;
}
