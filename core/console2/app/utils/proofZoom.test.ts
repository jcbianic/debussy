import assert from "node:assert/strict";
import test from "node:test";
import { ZOOM_MAX, anchorScroll, clampZoom, fitScale, stepIndex, wheelZoom, zoomPercent, zoomStep } from "./proofZoom.ts";

test("ajuster : l'image entière dans la fenêtre, jamais agrandie au-delà de sa taille naturelle", () => {
  assert.equal(fitScale(2560, 1600, 1280, 800), 0.5);
  assert.equal(fitScale(780, 1688, 1200, 844), 0.5);
  assert.equal(fitScale(400, 300, 1280, 800), 1);
  assert.equal(fitScale(0, 300, 1280, 800), 1);
  assert.equal(fitScale(400, 300, 0, 0), 1);
});

test("bornes du zoom : entre l'ajustement (ou 1) et ZOOM_MAX", () => {
  assert.equal(clampZoom(10, 0.5), ZOOM_MAX);
  assert.equal(clampZoom(0.1, 0.5), 0.5);
  assert.equal(clampZoom(0.8, 0.5), 0.8);
  assert.equal(clampZoom(0.5, 1), 1);
  assert.equal(clampZoom(Number.NaN, 0.5), 0.5);
  assert.equal(clampZoom(0, 0), 0.05);
});

test("+ et − : un cran de 1,25, bornés", () => {
  assert.equal(zoomStep(1, 1, 0.5), 1.25);
  assert.equal(zoomStep(1, -1, 0.5), 0.8);
  assert.equal(zoomStep(0.55, -1, 0.5), 0.5);
  assert.equal(zoomStep(ZOOM_MAX, 1, 0.5), ZOOM_MAX);
  assert.equal(zoomStep(1, -1, 1), 1);
});

test("molette : vers le haut zoome, vers le bas dézoome, borné, un grand cran de souris plafonné", () => {
  assert.ok(wheelZoom(1, -100, 0, 0.5) > 1);
  assert.ok(wheelZoom(1, 100, 0, 0.5) < 1);
  assert.equal(wheelZoom(1, 100000, 0, 0.5), wheelZoom(1, 200, 0, 0.5));
  assert.equal(wheelZoom(0.6, 200, 0, 0.5), 0.5);
  assert.equal(wheelZoom(3.9, -100000, 0, 0.5), ZOOM_MAX);
  assert.ok(Math.abs(wheelZoom(1, -3, 1, 0.5) - wheelZoom(1, -75, 0, 0.5)) < 1e-9);  // une ligne de souris vaut 25 px
  assert.equal(wheelZoom(1, 0, 0, 0.5), 1);
});

test("molette : le point sous le pointeur ne bouge pas", () => {
  assert.equal(anchorScroll(100, 200, 1, 2), 400);
  assert.equal(anchorScroll(400, 200, 2, 1), 100);
  assert.equal(anchorScroll(0, 50, 2, 1), 0);
  assert.equal(anchorScroll(30, 50, 0, 1), 30);
});

test("← / → : capture précédente ou suivante, en boucle", () => {
  assert.equal(stepIndex(0, 1, 3), 1);
  assert.equal(stepIndex(2, 1, 3), 0);
  assert.equal(stepIndex(0, -1, 3), 2);
  assert.equal(stepIndex(0, 1, 0), 0);
  assert.equal(zoomPercent(1.25), "125 %");
});
