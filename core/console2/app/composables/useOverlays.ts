import type { NewTaskOrigin } from "~/utils/newTask";

// États partagés des surcouches globales : recherche (⌘K) et nouvelle tâche (FAB, « + » d'un board, sidebar, ⌘J).
// La nouvelle tâche retient d'où on l'ouvre (`newTaskFrom`) : NewTask.vue en tire l'onglet de contexte actif (utils/newTask.ts).
export const useOverlays = () => {
  const newTask = useState("overlay-new-task", () => false);
  const newTaskFrom = useState<NewTaskOrigin>("overlay-new-task-from", () => ({ from: "screen" }));
  const openNewTask = (origin: NewTaskOrigin) => { newTaskFrom.value = origin; newTask.value = true; };
  return { search: useState("overlay-search", () => false), newTask, newTaskFrom, openNewTask };
};
