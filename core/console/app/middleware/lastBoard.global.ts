// Remembers the last board the Director opened, for the Home's « reprendre le dernier board » when nothing awaits.
export default defineNuxtRouteMiddleware((to) => { rememberBoard(to.path); });
