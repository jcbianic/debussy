export const TONES = ["active", "ok", "warn", "bad", "neutral"] as const;
export type Tone = (typeof TONES)[number];
