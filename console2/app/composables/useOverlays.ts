// États partagés des surcouches globales : recherche (⌘K) et nouvelle tâche (FAB).
export const useOverlays = () => ({
  search: useState("overlay-search", () => false),
  newTask: useState("overlay-new-task", () => false),
});
