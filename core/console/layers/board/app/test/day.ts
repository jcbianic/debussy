// An invented day of a journal, for the tests of the day network: no line of a real instance.
import type { JournalLine } from "../../../../app/utils/journal.ts";
import type { DayCall } from "../utils/boardDay.ts";

export const DAY = "2026-12-01";
export const BOARDS = [{ id: "forge", name: "Forge", color: "teal" }, { id: "quai", name: "Quai", color: "violet" }];

export const dayLine = (id: number, more: Partial<JournalLine> = {}): JournalLine => ({
  id, at: `${DAY}T09:00:00Z`, actor: "s1", actor_name: "ada.1", owner: "card:1", owner_name: "Une carte", parent: "board:forge", parent_name: "Forge",
  kind: "comment", text: "", note: "", to: 0, label: "", about: "", weight: "fact", role: "says", tone: "", state: "", state_label: "", state_rank: -1,
  state_ranks: 0, state_end: "", file: null, files: [], player: "ada", player_name: "Ada", has_face: false, ...more,
});

export const dayCall = (more: Partial<DayCall> = {}): DayCall => ({ player: "ada", player_name: "Ada", has_face: false, at: `${DAY}T09:00:00Z`, skills: {}, servers: {}, ...more });
