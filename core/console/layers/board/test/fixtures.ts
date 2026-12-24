import { readFileSync } from "node:fs";
import type { BoardFlow, BoardState, BoardView } from "../app/utils/boards.ts";

export const state = (id: string, sources: string[] | null = null, label = id): BoardState => ({ id, label, start: id === "todo", sources, when: "", end: "", fold: false, steward: null, demandable: [] });

export const BOARD: BoardView = {
  id: "flux", name: "Flux", description: "", created_at: "", updated_at: "", requester: "director", requester_name: "director", start: "todo",
  states: [state("todo", null, "À faire"), state("doing", ["todo"])], columns: [{ id: "all", label: "Tout", states: ["todo", "doing"], drain: false }],
  artifacts_first: [], types: [], issues: [], pulls: [], lots: [], lots_meaning: "", steward: { function: "board-steward", agent: "board-steward", agent_name: "board-steward", tunable: false }, activity: { first: "awaits", late: 0 }, routines: [], recipes: [], presets: [], preset: "", modified: false, watch: null, repositories: [{ id: "product", repository: "acme/p", role: "", default: true, product: true }], problem: "", bounded: false, project: "", statuses: {}, file: "", icon: "kanban", color: "", is_self: false, tests: [], targets: [], split_parent: "", group: "", group_rank: 0, capacity: 0, state_capacity: {}, state_pause: {}, paused: false, model: "", post: false,
};

export const DEBUSSY_FLOW: BoardFlow = JSON.parse(readFileSync(new URL("./debussy-flow.json", import.meta.url), "utf8"));
