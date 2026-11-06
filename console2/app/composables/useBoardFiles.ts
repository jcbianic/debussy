// Les fichiers qui définissent un board (thèmes, pipeline, workflows), lus au cœur en lecture seule : GET /api/board/<kind>/files, puis
// /api/board/<kind>/file?path=… pour le texte brut. Servi pour le board Auto-amélioration (`self`) seulement ; un 404 (démo, cœur plus ancien,
// autre board) veut dire « rien à montrer », ce n'est pas une panne. Aucune écriture : un changement passe par une carte et son Go.
import type { BoardFlow } from "~/utils/boardFlow";

export type BoardFileFormat = "json" | "yaml" | "md" | "text";
export type BoardFileRow = { path: string; label: string; format: BoardFileFormat; bytes: number };
export type BoardFilesView = { kind: string; files: BoardFileRow[] };
export type BoardFileView = { kind: string; path: string; format: BoardFileFormat; bytes: number; text: string };

// Le badge du format, d'après l'extension du chemin.
export const formatBadge = (path: string): string => {
  const ext = path.slice(path.lastIndexOf(".") + 1).toLowerCase();
  return ext === "yml" || ext === "yaml" ? "YAML" : ext === "json" ? "JSON" : ext === "md" ? "MD" : "TXT";
};
// La taille : « 512 o » sous 1 Ko, sinon en Ko (une décimale au plus, virgule française).
export const sizeLabel = (bytes: number): string =>
  bytes < 1024 ? `${bytes} o` : `${String(Math.round((bytes / 1024) * 10) / 10).replace(".", ",")} Ko`;
// Le fichier sur lequel s'ouvre le panneau : le premier de la liste.
export const firstOf = (files: readonly { path: string }[]): string | null => files[0]?.path ?? null;

// Le panneau a deux onglets : les étapes (le board décrit par operating/board-self.yaml) et les fichiers. Il s'ouvre sur les étapes dès
// qu'un flow existe, en kanban par défaut (l'autre vue est le workflow).
export type BoardTab = "steps" | "files";
export type BoardView = "kanban" | "workflow";
export const defaultTab = (flow: BoardFlow | null, _files: readonly { path: string }[]): BoardTab => (flow ? "steps" : "files");
export const defaultView = (): BoardView => "kanban";
// Le 404 du flow (démo, cœur plus ancien, YAML absent ou invalide) veut dire « rien à montrer » ; toute autre réponse est une panne.
export const flowFrom = (status: number | undefined): "empty" | "error" => (status === 404 ? "empty" : "error");

export function useBoardFiles(kind: "self" | "production") {
  const gw = useGateway();
  const files = useState<BoardFileRow[]>(`board-files-${kind}`, () => []);
  const path = useState<string | null>(`board-file-path-${kind}`, () => null);
  const text = useState(`board-file-text-${kind}`, () => "");
  const loading = useState(`board-file-loading-${kind}`, () => false);
  const error = useState(`board-file-error-${kind}`, () => "");
  const flow = useState<BoardFlow | null>(`board-flow-${kind}`, () => null);
  const available = computed(() => files.value.length > 0 || flow.value !== null);

  async function refresh() {
    if (kind !== "self" || !gw.live.value) { files.value = []; return; }
    try { files.value = (await gw.get<BoardFilesView>(`/api/board/${kind}/files`)).files; error.value = ""; }
    catch (e) { files.value = []; if (httpStatus(e) !== 404) error.value = httpMessage(e); }
  }
  async function refreshFlow() {
    if (kind !== "self" || !gw.live.value) { flow.value = null; return; }
    try { flow.value = await gw.get<BoardFlow>(`/api/board/${kind}/flow`); error.value = ""; }
    catch (e) { flow.value = null; if (flowFrom(httpStatus(e)) === "error") error.value = httpMessage(e); }
  }
  async function select(next: string) {
    path.value = next; loading.value = true; error.value = "";
    try {
      const view = await gw.get<BoardFileView>(`/api/board/${kind}/file`, { path: next });
      if (path.value === next) text.value = view.text;
    } catch (e) { if (path.value === next) { text.value = ""; error.value = httpMessage(e); } }
    finally { if (path.value === next) loading.value = false; }
  }
  // À l'ouverture du panneau : le fichier déjà choisi, sinon le premier.
  async function open() {
    const first = path.value && files.value.some((f) => f.path === path.value) ? path.value : firstOf(files.value);
    if (first) await select(first);
  }
  return { files, flow, path, text, loading, error, available, refresh, refreshFlow, select, open };
}
