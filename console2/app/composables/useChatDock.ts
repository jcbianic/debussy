// Le dock de conversation est global : ouvert depuis l'en-tête, une carte, une session ou un board.
// Ouvert depuis un board (proposition 2026-11-04-d24), il ne liste que les fils de ce board, `board-<kind>-<horodatage>` (`scope`), et en ouvre
// un nouveau avec AIOps ; ouvert d'ailleurs, il les liste tous. Seul le board Auto-amélioration (`self`) a ses discussions pour l'instant.
export type DockBoard = "self";
export const BOARD_AGENT = "ops";
export const boardScope = (kind: DockBoard) => `board-${kind}-`;
// Les fils d'une portée : ceux dont l'identifiant la commence ; sans portée, tous, dans le même ordre.
export const inScope = <T extends { id: string }>(threads: readonly T[], scope: string | null): T[] =>
  scope ? threads.filter((t) => t.id.startsWith(scope)) : [...threads];

// Le premier message proposé quand on discute d'un fichier de définition du board : il le nomme, le Directeur le complète avant d'envoyer.
export const aboutFile = (path: string) => `Fichier : \`${path}\` (board Auto-amélioration, lecture seule ; un changement passe par une carte et son Go).`;

export const useChatDock = () => ({
  open: useState("chat-open", () => false),
  threadId: useState<string | null>("chat-thread", () => null),
  scope: useState<string | null>("chat-scope", () => null),
  // Le brouillon du premier message d'une nouvelle discussion, consommé (vidé) par le dock dès qu'il l'a repris.
  draft: useState("chat-draft", () => ""),
  show(threadId?: string) { this.scope.value = null; this.open.value = true; if (threadId) this.threadId.value = threadId; },
  // Depuis un board : l'historique de ses fils d'abord, aucun ouvert d'office.
  showBoard(kind: DockBoard) { this.scope.value = boardScope(kind); this.threadId.value = null; this.open.value = true; },
  // Depuis le panneau « Définition » d'un board : la portée d'abord, le brouillon ensuite, que le dock reprend dans « Nouvelle discussion ».
  showBoardFile(kind: DockBoard, path: string) { this.showBoard(kind); this.draft.value = aboutFile(path); },
});
