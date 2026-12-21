import { scan, sticky, type Language, type Rule } from "./lexer.ts";

const word = (s: string) => new Set(s.split(" "));
const KEYWORDS = word("abstract as async await break case catch class const continue debugger declare default delete do else enum export extends finally for from function get if implements import in instanceof interface is keyof let namespace new of private protected public readonly return satisfies set static super switch this throw try type typeof var void while with yield");
const CONSTANTS = word("true false null undefined");
const NAMING = word("class interface type function enum");
const BEFORE_VALUE = word("return typeof instanceof in of void delete new throw case do else yield await");
/** Deeper than this, a template or a brace is no longer followed: the text stays exact, only the colour may be wrong. */
const DEEPEST = 32;

function quoted(line: string, at: number, quote: string): number {
  for (let i = at + 1; i < line.length; i++) {
    if (line[i] === "\\") i++;
    else if (line[i] === quote) return i + 1;
  }
  return line.length;
}

function regex(line: string, at: number): number {
  let inClass = false;
  for (let i = at + 1; i < line.length; i++) {
    const c = line[i];
    if (c === "\\") i++;
    else if (c === "[") inClass = true;
    else if (c === "]") inClass = false;
    else if (c === "/" && !inClass) {
      let end = i + 1;
      while (/[a-z]/.test(line[end] ?? "")) end++;
      return end - at;
    }
  }
  return 0;
}

type State = { comment: boolean; stack: string };

export const typescript: Language = {
  names: ["typescript", "ts", "javascript", "js"],
  extensions: ["ts", "mts", "cts", "js", "mjs", "cjs"],
  lex(line, state) {
    const was = (state ?? { comment: false, stack: "" }) as State;
    let { comment, stack } = was;
    let named = false;
    let divides = false;
    const top = () => stack[stack.length - 1];
    const push = (c: string) => { if (stack.length < DEEPEST) stack += c; };
    const rules: Rule[] = [
      (text, at) => {
        if (!comment && !text.startsWith("/*", at) || top() === "`") return undefined;
        const end = text.indexOf("*/", comment ? at : at + 2);
        comment = end < 0;
        return [(end < 0 ? text.length : end + 2) - at, "comment"];
      },
      (text, at) => {
        if (top() !== "`") return undefined;
        for (let i = at; i < text.length; i++) {
          if (text[i] === "\\") i++;
          else if (text[i] === "`" || text.startsWith("${", i)) {
            if (i > at) return [i - at, "string"];
            if (text[i] === "`") return stack = stack.slice(0, -1), divides = true, [1, "string"];
            return push("$"), divides = false, [2];
          }
        }
        return [text.length - at, "string"];
      },
      sticky(/\/\/.*/y, "comment"),
      (text, at) => (text[at] === "`" ? (push("`"), [1, "string"]) : undefined),
      (text, at) => (text[at] === '"' || text[at] === "'" ? (divides = true, [quoted(text, at, text[at]!) - at, "string"]) : undefined),
      (text, at) => {
        const n = text[at] === "/" && !divides ? regex(text, at) : 0;
        return n ? (divides = true, [n, "string"]) : undefined;
      },
      sticky(/[A-Za-z_$][\w$]*/y, (w) => {
        const kind = named ? "name" : KEYWORDS.has(w) ? "keyword" : CONSTANTS.has(w) ? "number" : undefined;
        named = NAMING.has(w);
        divides = !BEFORE_VALUE.has(w);
        return kind;
      }),
      sticky(/(?:0[xXoObB][\da-fA-F_]+|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d+)?)n?/y, () => ((divides = true), "number")),
      sticky(/\s+/y),
      (text, at) => {
        const c = text[at]!;
        if (c === "{") push("{");
        else if (c === "}" && top() === "$") return stack = stack.slice(0, -1), [1, "string"];
        else if (c === "}" && top() === "{") stack = stack.slice(0, -1);
        divides = c === ")" || c === "]";
        return [1];
      },
    ];
    return { tokens: scan(line, rules), state: { comment, stack } };
  },
};
