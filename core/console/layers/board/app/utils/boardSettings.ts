// What the board's configuration page says of its settings, as a model without a screen (the presenters read it, they do not decide it):
// for now the health of the board's file, which the banner above both modes tells.
import type { BoardFile, BoardView } from "./boards";

/** The page's two modes: what the board is configured to do (`view`), and its file with the drawing over it (`file`). */
export type BoardMode = "view" | "file";

export type BoardHealthTone = "ok" | "warn" | "bad";

/** The file's state, said once: `tone` (bad when nothing of it can be adopted, warn when something waits or is to be written anew), why, and what the banner lists. */
export type BoardHealth = {
  tone: BoardHealthTone;
  status: BoardFile["status"];
  problem: string;
  /** An edit not saved yet: the sections show the active definition, not the draft. */
  draft: boolean;
  migration: string;
  former: BoardView["former"];
};

/** The health of a board's file: read from the file's status, the board's own problem (its active definition no longer reads), a draft waiting, a migration and the former forms. */
export function boardHealth({ file, board, dirty }: { file: BoardFile | null; board: Pick<BoardView, "problem" | "migration" | "former">; dirty: boolean }): BoardHealth {
  const status = file?.status ?? "same";
  const problem = status === "invalid" ? file!.problem : board.problem;
  const bad = status === "invalid" || !!board.problem;
  const warn = status === "changed" || status === "missing" || dirty || !!board.migration || board.former.length > 0;
  return { tone: bad ? "bad" : warn ? "warn" : "ok", status, problem, draft: dirty, migration: board.migration, former: board.former };
}
