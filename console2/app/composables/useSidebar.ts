export const useSidebar = () => {
  // ?sidebar= : lien de démonstration, comme ?skin=
  const collapsed = usePref<boolean>("debussy-sidebar-collapsed", false, { key: "sidebar", accept: (q) => (q === "collapsed" || q === "open" ? q === "collapsed" : undefined) });
  return { collapsed, toggle: () => (collapsed.value = !collapsed.value) };
};

export const fmtIn = (min: number) => {
  const d = Math.floor(min / 1440), h = Math.floor((min % 1440) / 60), m = Math.round(min % 60);
  return d ? `${d} j ${h} h` : h ? `${h} h ${String(m).padStart(2, "0")}` : `${m} min`;
};
