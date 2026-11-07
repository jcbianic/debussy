// Lecture des capteurs Apple Silicon (`HostView.sensors`) pour l'affichage. Pures : l'horloge est passée en paramètre.
import type { HostSensorsView, HostView } from "../../contract/contract.ts";

export const MACMON_INSTALL = "brew install macmon";

// Seuils de température : un MacBook sans ventilateur tient 85 °C en charge, 95 °C est la zone où il bride.
export const tempLevel = (c: number): "ok" | "warn" | "bad" => (c >= 95 ? "bad" : c >= 85 ? "warn" : "ok");
export const swapLevel = (usedGb: number, totalGb: number): "ok" | "warn" | "bad" => {
  const r = totalGb > 0 ? usedGb / totalGb : 0;
  return r >= 0.9 ? "bad" : r >= 0.6 ? "warn" : "ok";
};

export type SensorsNotice = { kind: "install"; text: string; command: string } | { kind: "error"; text: string } | { kind: "stale"; text: string } | undefined;
// Ce qu'il faut dire quand les capteurs manquent. `off` (machine sans capteurs) ne dit rien : il n'y a rien à installer.
// `error` garde la dernière mesure : on dit son âge.
export function sensorsNotice(sensors: HostSensorsView | undefined, status: HostView["sensorsStatus"], nowMs: number): SensorsNotice {
  if (!status || status.state === "off") return undefined;
  if (status.state === "missing") return { kind: "install", text: status.reason, command: MACMON_INSTALL };
  const age = sensors ? Math.max(0, Math.round((nowMs - Date.parse(sensors.at)) / 1000)) : undefined;
  return sensors
    ? { kind: "stale", text: `${status.reason}. Dernière mesure il y a ${age! < 90 ? `${age} s` : `${Math.round(age! / 60)} min`}.` }
    : { kind: "error", text: status.reason };
}

export type SensorMetric = { key: string; label: string; value: string; sub?: string; level?: "ok" | "warn" | "bad" };
const w = (n: number) => `${n.toLocaleString("fr-FR", { minimumFractionDigits: n < 10 ? 1 : 0, maximumFractionDigits: n < 10 ? 1 : 0 })} W`;
// Les mesures à montrer, dans l'ordre : seulement celles que macmon a données (jamais de valeur par défaut).
export function sensorMetrics(s: HostSensorsView): SensorMetric[] {
  const out: SensorMetric[] = [];
  const total = s.powerW?.total;
  if (s.powerW && total !== undefined) {
    const p = s.powerW, parts = [["CPU", p.cpu], ["GPU", p.gpu], ["ANE", p.ane], ["RAM", p.ram]].flatMap(([k, v]) => (typeof v === "number" ? [`${k} ${w(v)}`] : []));
    out.push({ key: "power", label: "Puissance", value: w(total), sub: [...parts, ...(p.system === undefined ? [] : [`machine entière ${w(p.system)}`])].join(" · ") });
  }
  if (s.cpu?.e) out.push({ key: "e", label: "Cœurs E", value: `${s.cpu.e.percent} %`, ...(s.cpu.e.mhz === undefined ? {} : { sub: `${s.cpu.e.mhz} MHz` }) });
  if (s.cpu?.p) out.push({ key: "p", label: "Cœurs P", value: `${s.cpu.p.percent} %`, ...(s.cpu.p.mhz === undefined ? {} : { sub: `${s.cpu.p.mhz} MHz` }) });
  if (s.gpu) out.push({ key: "gpu", label: "GPU", value: `${s.gpu.percent} %`, ...(s.gpu.mhz === undefined ? {} : { sub: `${s.gpu.mhz} MHz` }) });
  if (s.tempC?.cpu !== undefined) out.push({ key: "temp", label: "Température", value: `${Math.round(s.tempC.cpu)} °C`, level: tempLevel(s.tempC.cpu), sub: s.tempC.gpu === undefined ? "CPU" : `CPU · GPU ${Math.round(s.tempC.gpu)} °C` });
  if (s.mem?.swapUsedGb !== undefined && s.mem.swapTotalGb !== undefined) out.push({ key: "swap", label: "Swap", value: `${s.mem.swapUsedGb.toLocaleString("fr-FR")} Go`, level: swapLevel(s.mem.swapUsedGb, s.mem.swapTotalGb), sub: `sur ${s.mem.swapTotalGb.toLocaleString("fr-FR")} Go` });
  return out;
}
