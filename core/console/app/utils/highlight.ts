// The shell's one reader of code: `highlight(lines, of)` cuts lines into coloured tokens. Each language is a private adapter in
// `highlight/` (a file, its test, a line in LANGUAGES, and its extensions in the card layer's `cardArtifactIsText`, which a test holds);
// nothing else is exported, since every export of a util is imported by Nuxt into the shell (ADR 0104, D1). `BaseCode` and `BaseTokens`
// draw what it answers.
import type { Language, Token } from "./highlight/lexer.ts";
import { html } from "./highlight/html.ts";
import { python } from "./highlight/python.ts";
import { typescript } from "./highlight/typescript.ts";

const LANGUAGES: readonly Language[] = [python, typescript, html];
/** A line longer than this stays raw: a minified file must not stall a rendering on the server. */
const LONGEST = 2000;

/** The language a fence's name (`py`) or a file's path (`core/x.py`) says, if the shell has it. */
function languageOf(of: string): Language | undefined {
  const key = of.toLowerCase();
  const extension = key.split("/").pop()?.split(".").slice(1).pop();
  return LANGUAGES.find((l) => l.names.includes(key)) ?? (extension ? LANGUAGES.find((l) => l.extensions.includes(extension)) : undefined);
}

/** Each line cut into tokens whose texts, end to end, give the line back exactly (an empty line gives none). `of` is a fence's language
 *  or a file's path; a language the shell does not know gives each line back whole, uncoloured. */
export function highlight(lines: readonly string[], of: string): Token[][] {
  const language = languageOf(of);
  let state: unknown;
  return lines.map((line) => {
    if (!line) return [];
    if (!language || line.length > LONGEST) return [{ text: line }];
    const lexed = language.lex(line, state);
    state = lexed.state;
    return lexed.tokens;
  });
}
