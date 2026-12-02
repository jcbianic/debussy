// Python for `highlight`: keywords, the name after def and class, decorators, constants and numbers, strings (prefixes, escapes, triple
// quotes carried from a line to the next) and comments. An f-string is one string: nothing inside its braces is coloured.
import { push, scan, sticky, type Language, type Rule, type Token } from "./lexer.ts";

const KEYWORDS = new Set("and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield match case".split(" "));
const CONSTANTS = new Set(["None", "True", "False"]);

/** How far a string body goes from `at`: past its closing `quote` (or to the end of the line), and whether it closed. */
function body(line: string, at: number, quote: string): [end: number, closed: boolean] {
  for (let i = at; i < line.length; i++) {
    if (line[i] === "\\") i++;
    else if (line.startsWith(quote, i)) return [i + quote.length, true];
  }
  return [line.length, false];
}

export const python: Language = {
  names: ["python", "py"],
  extensions: ["py", "pyi"],
  lex(line, state) {
    const tokens: Token[] = [];
    let open = typeof state === "string" ? state : null;
    let from = 0;
    if (open) {
      const [end, closed] = body(line, 0, open);
      push(tokens, line.slice(0, end), "string");
      if (closed) open = null;
      from = end;
    }
    let named = false;   // the next identifier is what def or class names
    const rules: Rule[] = [
      sticky(/#.*/y, "comment"),
      (text, at) => {
        const m = /(?:[rRbBuUfF]{1,2})?("""|'''|"|')/y;
        m.lastIndex = at;
        const head = m.exec(text);
        if (!head) return undefined;
        const quote = head[1]!, start = at + head[0].length;
        const [end, closed] = body(text, start, quote);
        if (quote.length === 3 && !closed) open = quote;
        return [end - at, "string"];
      },
      sticky(/[A-Za-z_]\w*/y, (word) => {
        const kind = named ? "name" : KEYWORDS.has(word) ? "keyword" : CONSTANTS.has(word) ? "number" : undefined;
        named = word === "def" || word === "class";
        return kind;
      }),
      sticky(/@[A-Za-z_][\w.]*/y, "name"),
      sticky(/(?:0[xXoObB][0-9a-fA-F_]+|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d+)?[jJ]?)/y, "number"),
    ];
    return { tokens: scan(line, rules, tokens, from), state: open };
  },
};
