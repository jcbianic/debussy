// Tiroir de navigation en largeur étroite : la sidebar y devient un panneau superposé.
export const useNav = () => ({ open: useState("nav-open", () => false), narrow: useState("nav-narrow", () => false) });

// Id de la carte affichée si la route est une page de carte (/board/tasks/<id>), sinon null.
export const useCardRoute = () => {
  const route = useRoute();
  return computed(() => { const m = route.path.match(/^\/board\/tasks\/([^/]+)/); return m ? decodeURIComponent(m[1]!) : null; });
};
