// Copié de debussy@791c1b0 (src/gateway/contract/host.ts), ne pas éditer ici.
// La machine, échantillonnée à la demande (`GET /api/host`, jamais dans le snapshot : elle change en continu).
// Gb = gibioctets (1024³), arrondis au dixième. `mem.usedGb` : total moins mémoire libre du système (selon l'OS,
// les caches peuvent y figurer comme utilisés). `swapGb` et `diskFreeGb` n'existent que quand l'OS sait les dire.
export type HostView = {
  at: string;
  name: string;
  os: string;
  cores: number;
  cpu: { percent: number; load: [number, number, number] };
  mem: { usedGb: number; totalGb: number; swapGb?: number };
  diskFreeGb?: number;
  // running : sessions locales en cours ; shared et reserved : emplacements locaux de chaque sorte ; max : leur total.
  // `cloud` : le pool nuage, hors de la machine (absent quand le cœur n'en a pas).
  sessions: { running: number; shared: number; reserved: number; max: number; cloud?: { running: number; max: number } };
  // Les capteurs Apple Silicon (`macmon`, `src/host-sensors.ts`) : présents seulement quand l'outil est installé et répond.
  // `sensorsStatus` dit pourquoi ils manquent (`off` : machine sans capteurs, rien à afficher ; `missing` : `macmon` absent ;
  // `error` : il n'a pas répondu, `sensors` garde alors la dernière mesure et son `at`). Rien n'est inventé quand un champ manque.
  sensors?: HostSensorsView;
  sensorsStatus?: { state: "off" | "missing" | "error"; reason: string };
};

// Un échantillon de `macmon pipe`. Pourcentages entiers, W et °C au dixième, Gb en gibioctets (1024³).
export type HostSensorsView = {
  source: "macmon";
  at: string;
  cpu?: { e?: { percent: number; mhz?: number }; p?: { percent: number; mhz?: number } };
  gpu?: { percent: number; mhz?: number };
  // `total` : CPU + GPU + ANE + RAM ; `system` : la machine entière (écran, ports…), quand macmon la mesure.
  powerW?: { cpu?: number; gpu?: number; ane?: number; ram?: number; total?: number; system?: number };
  tempC?: { cpu?: number; gpu?: number };
  mem?: { usedGb: number; totalGb: number; swapUsedGb?: number; swapTotalGb?: number };
};
