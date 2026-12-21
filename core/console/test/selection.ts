// `selectionchange` is dispatched by hand: happy-dom may not fire it by itself.
export async function select(from: Node, fromOffset: number, to: Node, toOffset: number) {
  const s = document.getSelection()!;
  s.setBaseAndExtent(from, fromOffset, to, toOffset);
  document.dispatchEvent(new Event("selectionchange"));
  await new Promise((r) => setTimeout(r, 0));
}

export function textIn(el: Element, text: string): Text {
  const walk = document.createTreeWalker(el, 4);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) if (n.textContent!.includes(text)) return n as Text;
  throw new Error(`no text « ${text} » in the element`);
}

export const unselect = async () => { document.getSelection()!.removeAllRanges(); document.dispatchEvent(new Event("selectionchange")); await new Promise((r) => setTimeout(r, 0)); };
