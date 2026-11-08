// Info-bulle partagée des graphiques : un seul état, une seule bulle (ChartTip) ; les graphiques et les barres HTML l'alimentent au survol.
export type TipRow = { color?: string; label: string; value: string };
export type TipData = { title: string; rows: TipRow[] };

export function useChartTip() {
  const tip = useState<{ data: TipData | null; x: number; y: number }>("chart-tip", () => ({ data: null, x: 0, y: 0 }));
  const show = (e: { clientX: number; clientY: number }, data: TipData) => { tip.value = { data, x: e.clientX, y: e.clientY }; };
  const hide = () => { if (tip.value.data) tip.value = { ...tip.value, data: null }; };
  return { tip, show, hide };
}
