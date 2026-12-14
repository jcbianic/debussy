#!/usr/bin/env node
// Writes a scene module's drawing to a file: node build.mjs scenes/current.mjs scenes/current.svg.txt   (the module exports curtainScene())
import { writeFileSync } from "node:fs";
import { resolve } from "node:path";
const { curtainScene } = await import(resolve(process.argv[2]));
const svg = curtainScene();
writeFileSync(process.argv[3], svg);
console.log(`${process.argv[3]}: ${Buffer.byteLength(svg)} bytes, ${svg.split("\n").filter(Boolean).length} layers`);
