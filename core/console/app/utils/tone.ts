// The tones the theme can wear (`data-tone`, see assets/css/components/base.css). A brick translates its states into tones; each
// tone's colour comes from the active palette, never from a component.
export const TONES = ["active", "ok", "warn", "bad", "neutral"] as const;
export type Tone = (typeof TONES)[number];
