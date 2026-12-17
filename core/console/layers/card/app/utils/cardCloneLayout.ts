// The clone's tree as geometry, pure and deterministic (card 254): a vertical git graph, the newest at the top. The trunk stands in the middle
// with its head first; a branch has a column beside it, its own commits above its fork; the branches at work are left, those at rest right.
// Nothing is measured in the DOM: a leaf's height follows its lines, the text columns have a fixed width and CSS cuts what overflows.
// The side, the order and the choice of the branches are the brick's (`CloneBranch.side`, the view's order): this only places them.
import type { CloneBranch, CloneTree } from "./cardClone.ts";

/** How many own commits of a branch are drawn; the others are « +k ». */
export const DOTS = 5;

type Side = "work" | "rest";
const WIDE = { COLW: 30, STEP: 15, DROW: 17, CURVH: 28, LGAP: 12, ELIDE: 4, HEAD: 64, LEAD: 22, PAD: 22, LW: 250, RW: 300, TRUNK: 64 };
const NARROW = { COLW: 15, STEP: 12, DROW: 14, CURVH: 22, LGAP: 8, ELIDE: 3, HEAD: 50, LEAD: 10, PAD: 6, LW: 120, RW: 104, TRUNK: 34 };
const LINE = 22, GAP = 5, PAD_Y = 6;

export interface LaneBox {
  branch: CloneBranch;
  side: Side;
  x: number;
  y: number;        // the head of the branch, where its leaf is
  fy: number;       // its fork, on the trunk
  last: number;     // its lowest drawn point
  dots: { y: number; open: boolean }[];
  more: number;     // own commits not drawn
  moreY: number;
  lines: number;
  leafTop: number;
  leafHeight: number;
}
export interface Foot { side: Side; n: number; x: number; y: number; fy: number; leafTop: number; leafHeight: number }
export interface Layout {
  narrow: boolean;
  width: number;
  height: number;
  header: number;
  tx: number;
  headY: number;
  tailY: number;
  bottom: number;
  lRight: number;   // right edge of the leaves at work
  rLeft: number;    // left edge of those at rest
  leafWidth: { work: number; rest: number };
  trunk: { lines: number; leafTop: number; leafHeight: number };
  lanes: LaneBox[];
  stops: { y: number; behind: number; fork: boolean; tickSide: 1 | -1 }[];
  elisions: { y: number; n: number }[];
  foot: Record<Side, Foot | null>;
}

type Row =
  | { t: "leaf"; lane: Lane; j: number }
  | { t: "dot"; lane: Lane; j: number }
  | { t: "more"; lane: Lane }
  | { t: "stop"; behind: number; fork: boolean; tickSide: 1 | -1 }
  | { t: "elide"; n: number }
  | { t: "trunk" }
  | { t: "tail" };
interface Lane { b: CloneBranch; side: Side; col: number }

const sign = (s: Side) => (s === "work" ? -1 : 1);
const height = (lines: number) => lines * LINE + (lines - 1) * GAP + PAD_Y;
/** A leaf's lines: its name with its distances (these take a line of their own when narrow), its worktree, its card with its sessions. */
const linesOf = (b: CloneBranch, narrow: boolean) => (narrow ? 2 : 1) + (b.worktree ? 1 : 0) + (b.card ? 1 : 0);

/** The branches' own commits, newest first, cut at DOTS; `open` for one that is not pushed. */
export function commitsOf(b: CloneBranch): { j: number; open: boolean }[] {
  const open = (j: number) => (b.gone ? false : !b.upstream ? true : j > b.ahead - b.unpushed);
  return Array.from({ length: Math.min(b.ahead, DOTS) }, (_, i) => ({ j: b.ahead - i, open: open(b.ahead - i) }));
}

function rowsOf(branches: readonly CloneBranch[], elide: number) {
  const lanes: Lane[] = branches.map((b) => ({ b, side: b.side === "spent" ? "rest" : b.side, col: 0 }));   // a drawn branch is never spent: the brick keeps those apart
  const forks = [...new Set([0, ...lanes.map((l) => l.b.behind)])].sort((a, b) => a - b);
  const rows: Row[] = [];
  const maxCol = { work: 0, rest: 0 };
  let prev = -1;
  for (const f of forks) {
    const gap = prev < 0 ? 0 : f - prev - 1;
    if (gap > 0 && gap <= elide) for (let k = prev + 1; k < f; k++) rows.push({ t: "stop", behind: k, fork: false, tickSide: 1 });
    else if (gap > elide) rows.push({ t: "stop", behind: prev + 1, fork: false, tickSide: 1 }, { t: "elide", n: gap - 2 }, { t: "stop", behind: f - 1, fork: false, tickSide: 1 });
    const group = lanes.filter((l) => l.b.behind === f);   // stable: the view's order, the first is the nearest
    for (const side of ["work", "rest"] as const) group.filter((l) => l.side === side).forEach((l, i) => { l.col = sign(side) * (i + 1); maxCol[side] = Math.max(maxCol[side], i + 1); });
    for (const l of group) {
      const dots = commitsOf(l.b);
      rows.push({ t: "leaf", lane: l, j: dots[0]?.j ?? 0 });
      dots.slice(1).forEach((d) => rows.push({ t: "dot", lane: l, j: d.j }));
      if (l.b.ahead > DOTS) rows.push({ t: "more", lane: l });
    }
    const left = group.some((l) => l.side === "work"), right = group.some((l) => l.side === "rest");
    rows.push(f === 0 ? { t: "trunk" } : { t: "stop", behind: f, fork: true, tickSide: right && !left ? -1 : 1 });
    prev = f;
  }
  rows.push({ t: "tail" });
  return { rows, maxCol };
}

/** The branches in the order they are drawn, top to bottom (by fork, then the view's order): the order the keys walk the tree in. */
export const cloneOrder = (branches: readonly CloneBranch[]): CloneBranch[] =>
  branches.map((b, i) => ({ b, i })).sort((x, y) => x.b.behind - y.b.behind || x.i - y.i).map((x) => x.b);

/** The tree's geometry for `width` pixels, `narrow` for a phone: the lanes, the trunk's stops, the elisions, the feet of each side. */
export function cloneLayout(tree: Pick<CloneTree, "branches" | "others">, narrow: boolean, width: number): Layout {
  const G = narrow ? NARROW : WIDE;
  const { rows, maxCol } = rowsOf(tree.branches, G.ELIDE);
  const others = { work: tree.others.filter((b) => b.side === "work").length, rest: tree.others.filter((b) => b.side === "rest").length };
  const cols = { work: Math.max(maxCol.work, others.work ? 1 : 0), rest: Math.max(maxCol.rest, others.rest ? 1 : 0) };
  const graphW = (cols.work + cols.rest) * G.COLW + 2 * G.LEAD;
  const need = 2 * G.PAD + G.LW + graphW + G.RW;
  const slack = Math.max(0, width - need) / 2;
  const lRight = G.PAD + slack + G.LW;
  const tx = lRight + G.LEAD + cols.work * G.COLW;
  const rLeft = tx + cols.rest * G.COLW + G.LEAD;
  const out: Layout = {
    narrow, width: Math.max(width, need), height: 0, header: G.HEAD, tx, headY: 0, tailY: 0, bottom: 0, lRight, rLeft,
    leafWidth: { work: G.LW, rest: G.RW }, trunk: { lines: narrow ? 3 : 2, leafTop: 0, leafHeight: height(narrow ? 3 : 2) },
    lanes: [], stops: [], elisions: [], foot: { work: null, rest: null },
  };
  const boxes = new Map<Lane, LaneBox>();
  const textBottom = { work: -1e9, rest: -1e9 };
  const place = (side: Side, y: number, h: number) => {
    const top = Math.max(y - 13, textBottom[side] + G.LGAP);
    textBottom[side] = top + h;
    return top;
  };
  let gy = G.HEAD + 22;
  let afterBranch = false;
  for (const r of rows) {
    const branchRow = r.t === "dot" || r.t === "more" || (r.t === "leaf");
    if (!branchRow && afterBranch) gy += G.CURVH - G.DROW;
    if (r.t === "leaf") {
      const l = r.lane, lines = linesOf(l.b, narrow), h = height(lines);
      const top = place(l.side, gy, h), y = top + 13;
      const box: LaneBox = { branch: l.b, side: l.side, x: tx + l.col * G.COLW, y, fy: 0, last: y, dots: [], more: Math.max(0, l.b.ahead - DOTS), moreY: 0, lines, leafTop: top, leafHeight: h };
      const first = commitsOf(l.b)[0];
      if (first) box.dots.push({ y, open: first.open });
      boxes.set(l, box); out.lanes.push(box);
      gy = y + G.DROW;
    } else if (r.t === "dot") {
      const box = boxes.get(r.lane)!;
      box.dots.push({ y: gy, open: commitsOf(r.lane.b).find((d) => d.j === r.j)!.open });
      box.last = gy; gy += G.DROW;
    } else if (r.t === "more") {
      const box = boxes.get(r.lane)!;
      box.moreY = gy + 3; box.last = box.moreY + 6; gy = box.moreY + G.DROW + 6;
    } else if (r.t === "stop") {
      out.stops.push({ y: gy, behind: r.behind, fork: r.fork, tickSide: r.tickSide });
      if (r.fork) for (const [l, box] of boxes) if (l.b.behind === r.behind) box.fy = gy;
      gy += G.STEP;
    } else if (r.t === "elide") {
      out.elisions.push({ y: gy + 8, n: r.n }); gy += 32;
    } else if (r.t === "trunk") {
      const top = place("work", gy, out.trunk.leafHeight);
      out.trunk.leafTop = top; out.headY = top + 13;
      for (const [l, box] of boxes) if (l.b.behind === 0) box.fy = out.headY;
      out.stops.push({ y: out.headY, behind: 0, fork: true, tickSide: 1 });
      gy = out.headY + G.STEP;
    } else {
      out.tailY = gy - G.STEP + 4; gy = out.tailY + 16;
    }
    afterBranch = branchRow;
  }
  out.bottom = out.tailY + 40;
  for (const side of ["work", "rest"] as const) {
    if (!others[side]) continue;
    const top = Math.max(out.tailY + 20, textBottom[side] + G.LGAP), y = top + 13, h = height(1);
    out.foot[side] = { side, n: others[side], x: tx + sign(side) * G.COLW, y, fy: y + 34, leafTop: top, leafHeight: h };
    textBottom[side] = top + h;
    out.bottom = Math.max(out.bottom, y + 52);
  }
  out.height = Math.max(textBottom.work, textBottom.rest, out.bottom) + 20;
  return out;
}

/** The path of a branch (or a foot) from its head, down its column, then bending into the trunk at its fork. */
export function lanePath(x: number, y: number, last: number, fy: number, tx: number): string {
  const k = Math.max(10, (fy - last) * 0.55);
  return `M${x} ${y} V${last} C${x} ${last + k} ${tx} ${fy - k} ${tx} ${fy}`;
}
