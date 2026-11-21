// The keys of the messages (ADR 0080). French is the reference: a key exists when `i18n/locales/fr.json` has it, and the typecheck
// refuses any other. `tk` marks a key held in data, where `t()` cannot be called (`definePageMeta`, `app.config`, the tables of
// enums); `label` (composables/useLabel.ts) is the one place that turns such a key into its text.
import type fr from "../../i18n/locales/fr.json";

type Keys<T, Prefix extends string = ""> = { [K in keyof T & string]: T[K] extends string ? `${Prefix}${K}` : Keys<T[K], `${Prefix}${K}.`> }[keyof T & string];

/** A key of the shell's catalogue. */
export type MessageKey = Keys<typeof fr>;

/** Marks `key` as a message key, without translating it: a key that does not exist fails `pnpm typecheck`. */
export const tk = <K extends MessageKey>(key: K): K => key;
