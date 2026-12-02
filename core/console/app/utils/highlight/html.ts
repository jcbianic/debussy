// HTML for `highlight`: tag names, attributes and their values, comments (carried from a line to the next), the doctype. A tag opened on
// a line may close on a later one, quote included. A script's content is TypeScript's, with its own state kept in this one; a style's
// stays bare until its closing tag.
import { push, sticky, type Language, type Rule, type Token } from "./lexer.ts";
import { typescript } from "./typescript.ts";

type State = {
  mode: "text" | "comment" | "tag";
  name: boolean;     // the next word is the tag's name
  raw: string;       // "script" or "style" while their content runs
  enters: string;    // the raw content this open tag starts at its ">"
  quote: string;     // the quote of an attribute value left open
  js: unknown;       // the state of TypeScript inside a script
};

const RAW = new Set(["script", "style"]);

export const html: Language = {
  names: ["html"],
  extensions: ["html", "htm"],
  lex(line, state) {
    const s: State = { ...((state as State | undefined) ?? { mode: "text", name: false, raw: "", enters: "", quote: "", js: undefined }) };
    const tokens: Token[] = [];
    const rules: Rule[] = [
      (text, at) => {        // an attribute value left open, or one opening here
        const quote = s.mode === "tag" ? s.quote || (`"'`.includes(text[at]!) ? text[at]! : "") : "";
        if (!quote) return undefined;
        const end = text.indexOf(quote, at + (s.quote ? 0 : 1));
        s.quote = end < 0 ? quote : "";
        return [(end < 0 ? text.length : end + 1) - at, "string"];
      },
      (text, at) => {        // a comment still open, or opened here
        if (s.mode === "comment" || (s.mode === "text" && text.startsWith("<!--", at))) {
          const end = text.indexOf("-->", s.mode === "comment" ? at : at + 4);
          s.mode = end < 0 ? "comment" : "text";
          return [(end < 0 ? text.length : end + 3) - at, "comment"];
        }
        return undefined;
      },
      (text, at) => (s.mode === "text" ? sticky(/<!doctype[^>]*>/yi, "keyword")(text, at) : undefined),
      (text, at) => {        // a tag opens: "<" or "</", then its name
        const m = s.mode === "text" ? /<(\/?)(?=[A-Za-z])/y : undefined;
        if (!m) return undefined;
        m.lastIndex = at;
        const open = m.exec(text);
        if (!open) return undefined;
        Object.assign(s, { mode: "tag", name: true, enters: "" });
        return [open[0].length];
      },
      (text, at) => {
        if (s.mode !== "tag") return undefined;
        if (s.name) {
          const name = /[A-Za-z][\w:.-]*/y;
          name.lastIndex = at;
          const word = name.exec(text)?.[0];
          if (!word) return undefined;
          s.name = false;
          s.enters = RAW.has(word.toLowerCase()) && text[at - 1] !== "/" ? word.toLowerCase() : "";
          return [word.length, "tag"];
        }
        if (text[at] === ">") {
          s.mode = "text";
          s.raw = s.enters;
          return [1];
        }
        return undefined;
      },
      (text, at) => (s.mode === "tag" ? sticky(/(?<==)[^\s"'<>]+/y, "string")(text, at) : undefined),
      (text, at) => (s.mode === "tag" ? sticky(/[^\s"'<>\/=]+/y, "attr")(text, at) : undefined),
    ];
    for (let at = 0; at < line.length; ) {
      if (s.raw) {          // a script's or a style's content, up to its closing tag
        const end = line.toLowerCase().indexOf(`</${s.raw}`, at);
        const stop = end < 0 ? line.length : end;
        if (s.raw === "script" && stop > at) {
          const lexed = typescript.lex(line.slice(at, stop), s.js);
          s.js = lexed.state;
          for (const t of lexed.tokens) push(tokens, t.text, t.kind);
        } else push(tokens, line.slice(at, stop));
        if (end >= 0) Object.assign(s, { raw: "", js: undefined });
        at = stop;
        continue;
      }
      let taken: ReturnType<Rule>;
      for (const rule of rules) if ((taken = rule(line, at))) break;
      const [length, kind] = taken ?? [1];
      push(tokens, line.slice(at, at + length), kind);
      at += length;
    }
    return { tokens, state: s };
  },
};
