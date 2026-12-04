// Remotion's entry: one composition, the film of a language's capture (its timeline is given as props by lib/rendre.mjs).
import React from "react";
import { Composition, registerRoot } from "remotion";
import { Film } from "./Film.jsx";
import { FPS, layout } from "./temps.mjs";

const Root = () => (
  <Composition
    id="console"
    component={Film}
    fps={FPS}
    width={1920}
    height={1200}
    durationInFrames={1}
    defaultProps={{ timeline: { viewport: { width: 1280, height: 800 }, plans: [] } }}
    calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, layout(props.timeline).total) })}
  />
);
registerRoot(Root);
