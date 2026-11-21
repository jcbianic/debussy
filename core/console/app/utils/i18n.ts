// The keys of the messages (ADR 0080). French is the reference: a key exists when the French catalogue of a layer has it, and the typecheck
// refuses any other. `tk` marks a key held in data, where `t()` cannot be called (`definePageMeta`, `app.config`, the tables of
// enums); `label` (composables/useLabel.ts) is the one place that turns such a key into its text.

/** A key of any layer's catalogue: `DebussyMessageKey` is written at `nuxt prepare` from the French catalogues of the layers in use
 * (modules/message-keys.ts), so that the shell knows a brick's keys without importing its catalogue. */
export type MessageKey = DebussyMessageKey;

/** Marks `key` as a message key, without translating it: a key that does not exist fails `pnpm typecheck`. */
export const tk = <K extends MessageKey>(key: K): K => key;
