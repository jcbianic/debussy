<script setup lang="ts">
import type { Device, Lang, ScreenBlock, ScreenSpec, ThemeMode } from "~/data/types";

const props = withDefaults(defineProps<{
  spec: ScreenSpec; device?: Device; lang?: Lang; theme?: ThemeMode;
  pins?: { x: number; y: number; n: number }[]; scale?: number;
}>(), { device: "mobile", lang: "fr", theme: "light", scale: 1 });
const emit = defineEmits<{ pin: [pos: { x: number; y: number }] }>();

// Mode commentaire : actif dès que le parent écoute @pin.
const inst = getCurrentInstance();
const pinning = () => !!inst?.vnode.props && ("onPin" in inst.vnode.props);

const size = computed(() => (props.device === "mobile" ? { w: 232, h: 440 } : { w: 440, h: 280 }));
const k = computed(() => Math.min(1, Math.max(0.5, props.scale)));
const outer = computed(() => ({ width: `${size.value.w * k.value}px`, height: `${size.value.h * k.value}px` }));
const inner = computed(() => ({ width: `${size.value.w}px`, height: `${size.value.h}px`, transform: `scale(${k.value})` }));

const tx = (l?: { fr: string; en: string }) => (l ? l[props.lang] : "");
const tone = (b: ScreenBlock) => b.tone ?? "neutral";

// Courbe déterministe : graine = valeur du bloc.
function seed(s: string) { let h = 2166136261; for (const c of s) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
function curve(value = "") {
  let h = seed(value || "x");
  const pts: [number, number][] = [];
  let y = 0.55;
  for (let i = 0; i < 9; i++) {
    h = Math.imul(h ^ (h >>> 15), 2246822519) >>> 0;
    y = Math.min(0.9, Math.max(0.12, y + ((h % 1000) / 1000 - 0.5) * 0.5));
    pts.push([(i / 8) * 200, y * 56]);
  }
  const line = pts.map((p) => p.join(",")).join(" ");
  return { line, area: `0,56 ${line} 200,56` };
}

function onClick(e: MouseEvent) {
  if (!pinning()) return;
  const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
  emit("pin", { x: Math.round(((e.clientX - r.left) / r.width) * 1000) / 10, y: Math.round(((e.clientY - r.top) / r.height) * 1000) / 10 });
}
const label = computed(() => `${props.spec.name}, ${props.device === "mobile" ? "mobile" : "bureau"}, ${props.lang === "fr" ? "français" : "anglais"}, thème ${props.theme === "dark" ? "sombre" : "clair"} (fil de fer simulé)`);
</script>

<template>
  <div class="ms-outer" :style="outer" role="img" :aria-label="label">
    <div class="ms" :data-theme="theme" :data-device="device" :data-pin="pinning()" :style="inner">
      <div v-if="device === 'desktop'" class="chrome"><i /><i /><i /><span class="url" /></div>
      <div v-else class="notch" />
      <div class="screen" @click="onClick">
        <template v-for="(b, i) in spec.blocks" :key="i">
          <div v-if="b.t === 'bar'" class="b-bar"><span class="dot" /><span>{{ tx(b.text) }}</span></div>
          <div v-else-if="b.t === 'title'" class="b-title">{{ tx(b.text) }}</div>
          <div v-else-if="b.t === 'text'" class="b-text">{{ tx(b.text) }}</div>
          <div v-else-if="b.t === 'banner'" class="b-banner" :data-tone="tone(b)">{{ tx(b.text) }}</div>
          <div v-else-if="b.t === 'button'" class="b-button" :data-tone="tone(b)">{{ tx(b.text) }}</div>
          <div v-else-if="b.t === 'row'" class="b-row"><span>{{ tx(b.text) }}</span><b :data-tone="tone(b)">{{ b.value }}</b></div>
          <div v-else-if="b.t === 'input'" class="b-input"><span>{{ tx(b.text) }}</span><em v-if="b.value">{{ b.value }}</em></div>
          <div v-else-if="b.t === 'chart'" class="b-chart" :data-tone="tone(b)">
            <div v-if="b.text" class="cl"><span>{{ tx(b.text) }}</span><b v-if="b.value">{{ b.value }}</b></div>
            <svg viewBox="0 0 200 56" preserveAspectRatio="none" aria-hidden="true">
              <polygon :points="curve(b.value ?? b.text?.fr).area" class="area" />
              <polyline :points="curve(b.value ?? b.text?.fr).line" class="ln" />
            </svg>
          </div>
          <span v-else-if="b.t === 'badge'" class="b-badge" :data-tone="tone(b)">{{ tx(b.text) }}</span>
          <div v-else class="b-spacer" />
        </template>
        <span v-for="p in pins" :key="p.n" class="pin" :style="{ left: `${p.x}%`, top: `${p.y}%` }">{{ p.n }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ms-outer { position: relative; flex: none; max-width: 100%; }
.ms {
  --ms-bg: #fbfbfa; --ms-surface: #f0f0ee; --ms-line: #d9d9d5; --ms-ink: #20201e; --ms-ink2: #5b5b57; --ms-frame: #c9c9c4; --ms-accent: #3f5fd0;
  --ms-ok: #2e8a55; --ms-warn: #b7791f; --ms-bad: #c0392b;
  transform-origin: top left; position: absolute; left: 0; top: 0;
  display: flex; flex-direction: column; overflow: hidden; background: var(--ms-bg); color: var(--ms-ink);
  border: 1.5px solid var(--ms-frame); font: 11px/1.35 var(--sk-font-ui); box-sizing: border-box;
}
.ms[data-theme="dark"] {
  --ms-bg: #17181a; --ms-surface: #232427; --ms-line: #36373b; --ms-ink: #ecece8; --ms-ink2: #a3a39e; --ms-frame: #4a4b50; --ms-accent: #8aa2ff;
  --ms-ok: #5fcf8e; --ms-warn: #e0b04a; --ms-bad: #f0756a;
}
.ms[data-device="mobile"] { border-radius: 26px; }
.ms[data-device="desktop"] { border-radius: 8px; }
.notch { position: absolute; top: 6px; left: 50%; width: 46px; height: 6px; margin-left: -23px; border-radius: 4px; background: var(--ms-frame); z-index: 2; }
.ms[data-device="mobile"] .screen { padding-top: 22px; }
.chrome { display: flex; align-items: center; gap: 5px; height: 22px; padding: 0 9px; background: var(--ms-surface); border-bottom: 1px solid var(--ms-line); flex: none; }
.chrome i { width: 7px; height: 7px; border-radius: 50%; background: var(--ms-frame); }
.chrome .url { margin-left: 10px; height: 9px; width: 38%; border-radius: 5px; background: var(--ms-line); }
.screen { position: relative; flex: 1; min-height: 0; overflow: hidden; display: flex; flex-direction: column; gap: 8px; padding: 10px 14px; }
.ms[data-pin="true"] .screen { cursor: crosshair; }
.ms[data-device="mobile"] .screen { padding-left: 14px; padding-right: 14px; }
.ms[data-device="desktop"] .screen { padding: 12px 22px; }

.b-bar { display: flex; align-items: center; gap: 7px; margin: -10px -14px 0; padding: 9px 14px; background: var(--ms-surface); border-bottom: 1px solid var(--ms-line); font-weight: 600; font-size: 11.5px; }
.ms[data-device="desktop"] .b-bar { margin: -12px -22px 0; }
.b-bar .dot { width: 9px; height: 9px; border-radius: 3px; background: var(--ms-accent); }
.b-title { font-size: 15px; line-height: 1.2; font-weight: 700; letter-spacing: -0.01em; margin-top: 2px; }
.b-text { color: var(--ms-ink2); font-size: 11px; line-height: 1.45; }
.b-banner { padding: 8px 10px; border-radius: 6px; font-size: 10.5px; line-height: 1.4; border: 1px solid color-mix(in srgb, var(--t, var(--ms-ink2)) 40%, transparent); background: color-mix(in srgb, var(--t, var(--ms-ink2)) 14%, var(--ms-bg)); }
.b-banner[data-tone="ok"] { --t: var(--ms-ok); } .b-banner[data-tone="warn"] { --t: var(--ms-warn); } .b-banner[data-tone="bad"] { --t: var(--ms-bad); } .b-banner[data-tone="accent"] { --t: var(--ms-accent); }
.b-button { display: grid; place-items: center; padding: 8px 10px; border-radius: 7px; font-weight: 600; font-size: 11px; background: var(--ms-ink); color: var(--ms-bg); }
.b-button[data-tone="accent"] { background: var(--ms-accent); color: #fff; }
.b-button[data-tone="ok"] { background: var(--ms-ok); color: #fff; } .b-button[data-tone="warn"] { background: var(--ms-warn); color: #fff; } .b-button[data-tone="bad"] { background: var(--ms-bad); color: #fff; }
.ms[data-theme="dark"] .b-button[data-tone="ok"], .ms[data-theme="dark"] .b-button[data-tone="warn"], .ms[data-theme="dark"] .b-button[data-tone="bad"], .ms[data-theme="dark"] .b-button[data-tone="accent"] { color: #111; }
.b-row { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; padding: 6px 0; border-bottom: 1px solid var(--ms-line); font-size: 11px; }
.b-row b { font-weight: 600; font-variant-numeric: tabular-nums; color: var(--t, var(--ms-ink)); }
.b-row b[data-tone="ok"] { --t: var(--ms-ok); } .b-row b[data-tone="warn"] { --t: var(--ms-warn); } .b-row b[data-tone="bad"] { --t: var(--ms-bad); } .b-row b[data-tone="accent"] { --t: var(--ms-accent); }
.b-input { display: flex; justify-content: space-between; gap: 8px; padding: 8px 10px; border: 1px solid var(--ms-line); border-radius: 6px; color: var(--ms-ink2); background: var(--ms-surface); font-size: 11px; }
.b-input em { font-style: normal; color: var(--ms-ink); font-variant-numeric: tabular-nums; }
.b-chart { padding: 6px 0 0; }
.cl { display: flex; justify-content: space-between; font-size: 10.5px; color: var(--ms-ink2); margin-bottom: 3px; }
.cl b { color: var(--ms-ink); font-variant-numeric: tabular-nums; }
.b-chart svg { display: block; width: 100%; height: 56px; --c: var(--ms-ink2); border-bottom: 1px solid var(--ms-line); }
.b-chart[data-tone="accent"] svg { --c: var(--ms-accent); } .b-chart[data-tone="ok"] svg { --c: var(--ms-ok); } .b-chart[data-tone="warn"] svg { --c: var(--ms-warn); } .b-chart[data-tone="bad"] svg { --c: var(--ms-bad); }
.area { fill: color-mix(in srgb, var(--c) 16%, transparent); }
.ln { fill: none; stroke: var(--c); stroke-width: 1.8; vector-effect: non-scaling-stroke; stroke-linejoin: round; }
.b-badge { align-self: flex-start; padding: 2px 8px; border-radius: 99px; font-size: 10px; font-weight: 600; border: 1px solid color-mix(in srgb, var(--t, var(--ms-ink2)) 45%, transparent); color: var(--t, var(--ms-ink2)); background: color-mix(in srgb, var(--t, var(--ms-ink2)) 12%, transparent); }
.b-badge[data-tone="ok"] { --t: var(--ms-ok); } .b-badge[data-tone="warn"] { --t: var(--ms-warn); } .b-badge[data-tone="bad"] { --t: var(--ms-bad); } .b-badge[data-tone="accent"] { --t: var(--ms-accent); }
.b-spacer { flex: 1; min-height: 6px; }
.pin { position: absolute; width: 18px; height: 18px; margin: -9px 0 0 -9px; display: grid; place-items: center; border-radius: 50%; background: var(--ms-accent); color: #fff; font-size: 10px; font-weight: 700; border: 1.5px solid var(--ms-bg); pointer-events: none; }
.ms[data-theme="dark"] .pin { color: #111; }
</style>
