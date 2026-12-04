// The film: the capture's stills in order, each held its time, with a fade between two stills (longer between two plans), and the cursor
// Playwright does not film, drawn where the capture went (`to`) and pressed (`click`: a press and a ring; without it, a glide, as a drag's), and a camera that eases onto the area a step frames (its `focus`), so the text
// stays legible in the page's player. Props: the timeline of capter.mjs.
import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { FPS, layout } from "./temps.mjs";

const FADE = 6, PLAN_FADE = 9;          // frames: between two stills of a plan, between two plans
const SETTLE = 0.3, MOVE = 0.75, PRESS = 0.12;   // seconds: before the cursor leaves, its glide, from arrival to click
const PAN = 0.9;                                    // seconds: the camera's move onto a new focus

export const Film = ({ timeline }) => {
  const frame = useCurrentFrame();
  const { width } = useVideoConfig();
  const k = width / timeline.viewport.width;   // CSS pixels of the capture -> pixels of the film
  const { steps } = layout(timeline);
  const i = Math.max(0, steps.findIndex((s) => frame >= s.at && frame < s.at + s.length));
  const s = steps[i], next = steps[i + 1];
  const fade = next ? (next.first ? PLAN_FADE : FADE) : 0;
  const into = next ? interpolate(frame, [s.at + s.length - fade, s.at + s.length], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 0;

  // The cursor: it waits, glides to its target, presses; between plans it fades with the still.
  const t = (frame - s.at) / FPS;
  let pos = s.from, press = 0, ring = 0;
  if (s.to) {
    const glide = Math.min(MOVE, Math.max(0.35, s.hold - SETTLE - PRESS - 0.35));
    const p = interpolate(t, [SETTLE, SETTLE + glide], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.45, 0, 0.2, 1) });
    pos = { x: s.from.x + (s.to.x - s.from.x) * p, y: s.from.y + (s.to.y - s.from.y) * p };
    const clickAt = SETTLE + glide + PRESS;
    if (s.click) {
      press = interpolate(t, [clickAt - 0.06, clickAt, clickAt + 0.12], [0, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      ring = t >= clickAt ? Math.min(1, (t - clickAt) / 0.45) : 0;
    }
  } else if (!s.first || i === 0) pos = s.from;
  // The camera: from the previous step's frame to this one's, at the start of the step.
  const c = interpolate(t, [0, PAN], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.33, 0, 0.15, 1) });
  const mix = (a, b) => a + (b - a) * c;
  const zoom = mix(s.before.zoom, s.cam.zoom), ox = mix(s.before.ox, s.cam.ox), oy = mix(s.before.oy, s.cam.oy);
  const at = (p) => ({ x: (p.x - ox) * zoom * k, y: (p.y - oy) * zoom * k });   // a point of the capture on the film
  const cur = at(pos);
  const shown = s.cursor ? 1 - (next && next.first && !next.cursor ? into : 0) : (next && next.first && next.cursor ? into : 0);

  return (
    <AbsoluteFill style={{ backgroundColor: "#0b0d1f" }}>
      <div style={{ position: "absolute", inset: 0, transformOrigin: "0 0", transform: `scale(${zoom}) translate(${-ox * k}px, ${-oy * k}px)` }}>
        <Img src={staticFile(s.img)} style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }} />
        {next && into > 0 ? <Img src={staticFile(next.img)} style={{ position: "absolute", inset: 0, width: "100%", height: "100%", opacity: into }} /> : null}
      </div>
      {ring > 0 && ring < 1 ? (
        <div style={{
          position: "absolute", left: cur.x, top: cur.y, width: 44 * k, height: 44 * k, marginLeft: -22 * k, marginTop: -22 * k,
          borderRadius: "50%", border: `${2 * k}px solid rgba(255,255,255,${0.85 * (1 - ring)})`, transform: `scale(${0.4 + ring * 0.8})`,
        }} />
      ) : null}
      {shown > 0 ? (
        <svg viewBox="0 0 20 24" style={{ position: "absolute", left: cur.x - 2 * k, top: cur.y - 1.5 * k, width: 20 * k, height: 24 * k, opacity: shown, transform: `scale(${1 - press * 0.12})`, transformOrigin: "2px 1.5px", filter: `drop-shadow(0 ${1.5 * k}px ${2.5 * k}px rgba(0,0,0,.55))` }}>
          <path d="M2 1.5 L2 19 L6.4 14.8 L9.3 21.6 L12.4 20.3 L9.5 13.6 L15.6 13.6 Z" fill="#fff" stroke="#0b0d1f" strokeWidth="1.3" strokeLinejoin="round" />
        </svg>
      ) : null}
    </AbsoluteFill>
  );
};
