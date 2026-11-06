// L'historique de la machine (extension Guildery, `GET /api/host/history?period=`, console2/gateway/guildery_gateway/host_history.py) : un relevé
// toutes les 5 min sur 24 h et 7 j (source « fine »), un par heure sur 30 j (source « hourly »). Les clés sont celles du cœur (snake_case) ; chacune
// peut manquer, un relevé manquant n'est jamais un zéro. Lecture seule.
export const HOST_HISTORY_PERIODS = ["24h", "7d", "30d"] as const;
export type HostHistoryPeriod = (typeof HOST_HISTORY_PERIODS)[number];

export type HostReading = {
  at: string;
  load?: number; cores?: number; cpu_wait_pct?: number; mem_avail_pct?: number; swap_pct?: number;
  disk_root_pct?: number; disk_home_pct?: number; workers?: number;
  [temp: `temp_${string}`]: number | undefined;
};

export type HostHistoryView = {
  period: HostHistoryPeriod;
  source: "fine" | "hourly";
  stepS: number;          // 300 ou 3600 : l'écart normal entre deux relevés
  since: string | null;   // l'instant du plus ancien relevé de la fenêtre, null s'il n'y en a pas
  points: HostReading[];
};
