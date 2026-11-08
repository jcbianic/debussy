// Le modèle de la brique Board côté console, sans Vue ni Nuxt : les formes de la passerelle (elles miroitent
// core/domain/debussy/board/views.py) et les règles d'affichage. Testé par `pnpm test`. La console ne décide rien : elle range les cartes
// dans les colonnes que le board déclare et propose les états où une carte peut aller depuis le sien (`from`) ; ce qu'il faut pour y entrer
// (`when`), c'est la passerelle qui le juge, et la console montre son refus.

export interface BoardState { id: string; label: string; start: boolean; sources: string[] | null; when: string }
export interface BoardColumn { id: string; label: string; states: string[] }
export interface BoardArtifact { id: string; label: string }
export interface BoardMaster { model: string; instructions: string }
export interface BoardView {
  id: string; name: string; description: string; created_at: string; updated_at: string; requester: string; start: string;
  states: BoardState[]; columns: BoardColumn[]; artifacts: BoardArtifact[]; master: BoardMaster;
}
export type BoardFileStatus = "same" | "changed" | "invalid" | "missing";
export interface BoardFile { path: string; status: BoardFileStatus; problem: string; text: string }
/** Une session que le board possède, telle que la passerelle la donne (les champs que la brique Board montre). */
export interface BoardSession { id: string; name: string; status: string; title: string; role: string; archived: boolean; started_at: string }
export interface BoardDetail { board: BoardView; definition: string; file: BoardFile; master: BoardSession | null; sessions: BoardSession[] }
export interface BoardUnloaded { id: string; path: string; problem: string }
/** Un board en création : la session qui écrit son fichier, jusqu'à ce que la passe l'enregistre. */
export interface BoardPending { id: string; session: string; status: string }
export interface BoardListing { boards: BoardView[]; total: number; unloaded: BoardUnloaded[]; pending: BoardPending[] }
/** Le formulaire d'un nouveau board, et ce que la passerelle en reçoit (POST /boards) : une session écrit son fichier à partir de là. */
export interface NewBoard { id: string; name: string; brief: string }
/** Une carte posée sur le board, telle que la passerelle la donne (GET /cards?board=) : les champs que le board montre. */
export interface BoardCard { id: number; title: string; state: string; updated_at: string }
export interface BoardCards { cards: BoardCard[]; total: number }
/** Ce que la passerelle répond quand on demande un board (sa session d'auteur) ou qu'on parle à son master. */
export interface BoardTold { outcome: string; session: string; name: string; why?: string }

/** Un état du board dans sa colonne, avec les cartes qui y sont. */
export interface BoardLane extends BoardState { cards: BoardCard[] }
export interface BoardLaneColumn { id: string; label: string; lanes: BoardLane[]; count: number }

const BOARD_ID = /^[a-z0-9][a-z0-9._-]{0,39}$/;

export const emptyNewBoard = (): NewBoard => ({ id: "", name: "", brief: "" });

/** Un id de board bien formé suffit : il nomme son fichier. */
export const canCreateBoard = (f: NewBoard) => BOARD_ID.test(f.id.trim());

/** Ce que la passerelle reçoit : les champs taillés. */
export const toBoardRequest = (f: NewBoard): NewBoard => ({ id: f.id.trim(), name: f.name.trim(), brief: f.brief.trim() });

/** Les colonnes du board, chacune avec ses états dans l'ordre, et dans chaque état ses cartes (les plus récentes d'abord). */
export function boardColumns(board: BoardView, cards: readonly BoardCard[]): BoardLaneColumn[] {
  const byState = new Map<string, BoardCard[]>();
  for (const c of cards) byState.set(c.state, [...(byState.get(c.state) ?? []), c]);
  const state = new Map(board.states.map((s) => [s.id, s]));
  return board.columns.map((col) => {
    const lanes = col.states.flatMap((id) => { const s = state.get(id); return s ? [{ ...s, cards: byState.get(id) ?? [] }] : []; });
    return { id: col.id, label: col.label, lanes, count: lanes.reduce((n, l) => n + l.cards.length, 0) };
  });
}

/** Les cartes dont l'état n'est pas un état du board (posées avant que sa définition change, ou sans état). */
export function boardStrays(board: BoardView, cards: readonly BoardCard[]): BoardCard[] {
  const known = new Set(board.states.map((s) => s.id));
  return cards.filter((c) => !known.has(c.state));
}

/** Les états où une carte peut aller depuis le sien, d'après `from` (sans `from` : de partout). La passerelle juge le reste. */
export function boardTargets(board: BoardView, state: string): BoardState[] {
  return board.states.filter((s) => s.id !== state && (s.sources === null || s.sources.includes(state)));
}

/** D'où l'on entre dans un état, en mots. */
export function boardSources(s: BoardState): string {
  if (s.sources === null) return "depuis tout état";
  return s.sources.length ? `depuis ${s.sources.join(", ")}` : "depuis aucun état";
}

/** Le fichier du board à côté de sa définition active, en mots. */
export function boardFileText(f: BoardFile): string {
  switch (f.status) {
    case "same": return "à jour : la définition active est celle du fichier";
    case "changed": return "modifié à la main : la prochaine passe du moteur l'adopte";
    case "invalid": return "invalide : le board reste sur sa dernière définition valide";
    case "missing": return "absent : le board garde sa dernière définition";
  }
}

/** Le texte à éditer : celui du fichier quand il existe (le brouillon du Directeur), sinon la définition active. */
export const boardDraft = (d: BoardDetail): string => (d.file.status === "missing" ? d.definition : d.file.text);
