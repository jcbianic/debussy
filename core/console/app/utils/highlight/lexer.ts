// What every language of the shell's `highlight` shares: the contract of a language and the loop that cuts a line by its rules. The
// text is kept by construction: a character no rule takes becomes bare text, and neighbours of one kind are merged. Private to
// `highlight.ts` (no index.ts here: Nuxt would import it into the shell).

export type Kind = "keyword" | "string" | "comment" | "number" | "name" | "tag" | "attr";
export type Token = { text: string; kind?: Kind };

/** A rule takes the text at `at` and says how long it is and of which kind (none: bare), or takes nothing. Never an empty take. */
export type Rule = (line: string, at: number) => [length: number, kind?: Kind] | undefined;

/** A language: its names and extensions (lower case), and one line cut into tokens, with the state it hands to the next line. */
export interface Language {
  names: readonly string[];
  extensions: readonly string[];
  lex(line: string, state: unknown): { tokens: Token[]; state: unknown };
}

/** The rule of a sticky regex (flag `y`, no nested quantifier: a rendering on the server must not hang). */
export function sticky(re: RegExp, kind?: Kind | ((text: string) => Kind | undefined)): Rule {
  return (line, at) => {
    re.lastIndex = at;
    const text = re.exec(line)?.[0];
    return text ? [text.length, typeof kind === "function" ? kind(text) : kind] : undefined;
  };
}

/** Adds text to the tokens, merging it into the last one of the same kind. */
export function push(tokens: Token[], text: string, kind?: Kind): void {
  if (!text) return;
  const last = tokens[tokens.length - 1];
  if (last && last.kind === kind) last.text += text;
  else tokens.push(kind ? { text, kind } : { text });
}

/** Cuts `line` from `from` by the first rule that takes each position, into `tokens`. */
export function scan(line: string, rules: readonly Rule[], tokens: Token[] = [], from = 0): Token[] {
  let at = from;
  while (at < line.length) {
    let taken: ReturnType<Rule>;
    for (const rule of rules) if ((taken = rule(line, at))) break;
    const [length, kind] = taken ?? [1];
    push(tokens, line.slice(at, at + length), kind);
    at += length;
  }
  return tokens;
}
