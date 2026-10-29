export const useSidebar = () => {
  const collapsed = useCookie<boolean>("debussy-sidebar-collapsed", { default: () => false, maxAge: 60 * 60 * 24 * 365 });
  const q = useRoute().query.sidebar; // lien de démonstration, comme ?skin=
  if (q === "collapsed" || q === "open") collapsed.value = q === "collapsed";
  return { collapsed, toggle: () => (collapsed.value = !collapsed.value) };
};

export const fmtIn = (min: number) => {
  const d = Math.floor(min / 1440), h = Math.floor((min % 1440) / 60), m = Math.round(min % 60);
  return d ? `${d} j ${h} h` : h ? `${h} h ${String(m).padStart(2, "0")}` : `${m} min`;
};
