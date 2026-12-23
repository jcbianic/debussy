// The report's own reading of the console (`complexity_console`, core/tools/report.py): the files, parsers and ignores of the lint, less its rules, which are `pnpm lint`'s to run. The one
// rule it counts, and its limit, are said by the command.
import config from "./eslint.config.mjs";

/* A part of `ignores` alone is what the whole lint ignores: it stays so, and one whose rules are taken out never becomes so, for it says `files` (every one, when it said none). */
export const lessRules = ({ rules, ...part }) => (rules ? { files: ["**/*"], ...part } : part);

export default (await config).map(lessRules);
