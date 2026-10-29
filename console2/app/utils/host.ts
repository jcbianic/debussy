// La machine telle que les écrans l'affichent, et la pression qu'elle subit. Sans dépendance Nuxt : importable par les tests (node --test).
import type { HostView } from "@contract";

// En démo, l'échantillon simulé (avec « qui consomme ») ; sur un cœur, l'échantillon réel,
// où swap et disque sont facultatifs (absents : l'OS ne sait pas les dire, jamais inventés).
export type HostDisplay = {
  name: string; os: string; cores: number;
  cpu: { percent: number; load: [number, number, number] };
  mem: { usedGb: number; totalGb: number; swapGb?: number };
  diskFreeGb?: number;
  procs?: { id: string; what: string; cpu: number; memGb: number }[];
  sessions?: HostView["sessions"];
  // Capteurs Apple Silicon (macmon) et, quand ils manquent, pourquoi : tels que le cœur les donne.
  sensors?: HostView["sensors"];
  sensorsStatus?: HostView["sensorsStatus"];
  at?: string;
};
export const hostOf = (h: HostView | null): HostDisplay | null => (h ? { name: h.name, os: h.os, cores: h.cores, cpu: h.cpu, mem: h.mem, ...(h.diskFreeGb === undefined ? {} : { diskFreeGb: h.diskFreeGb }), sessions: h.sessions, ...(h.sensors === undefined ? {} : { sensors: h.sensors }), ...(h.sensorsStatus === undefined ? {} : { sensorsStatus: h.sensorsStatus }), at: h.at } : null);

// Pression machine : le pire de CPU et mémoire (seulement quand le cœur la mesure).
export const pressureOf = (h: HostDisplay | null) => {
  if (!h) return { level: "ok", cpu: 0, mem: 0, worst: 0 } as const;
  const mem = (h.mem.usedGb / h.mem.totalGb) * 100;
  const worst = Math.max(h.cpu.percent, mem);
  return { level: worst >= 90 ? "critical" : worst >= 70 ? "warn" : "ok", cpu: h.cpu.percent, mem: Math.round(mem), worst: Math.round(worst) } as const;
};
