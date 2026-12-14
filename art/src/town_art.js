// Pixel art for the ice cream truck game, made with the codixel skill.
// Reads the map straight out of town.py, so the art always matches the game.
//
// Run from the project folder:  node art/src/town_art.js
// Writes the game's art (assets/world.png, assets/sprites.png, assets/art.json)
// and preview sheets for checking it (art/preview/).
const P = require(process.env.HOME + "/.claude/skills/codixel/core/pixel.js");
const fs = require("fs");

// ---------------------------------------------------------------- the map
const MAP = [...fs.readFileSync("town.py", "utf8").match(/MAP = \[([\s\S]*?)\]/)[1].matchAll(/"([^"]+)"/g)].map((m) => m[1]);
const ROWS = MAP.length, COLS = MAP[0].length, T = 16;
const MX = 8, MY = 5;                       // tiles of extra land around the map, so the truck can always be centred
const PLACE = { U: "Duke campus", D: "Downtown", B: "The ballpark", E: "Eno River", S: "Southpoint Mall", H: "Depot", R: "Rival depot" };
const where = {};
MAP.forEach((row, r) => [...row].forEach((ch, c) => { if (PLACE[ch]) where[ch] = [r, c]; }));

// Past the edge of the map, highways and the river carry on; everything else is woods.
const tile = (r, c) => {
  if (r < 0 || r >= ROWS) return "T";
  if (c < 0 || c >= COLS) { const e = MAP[r][c < 0 ? 0 : COLS - 1]; return e === "=" || e === "~" ? e : "T"; }
  return MAP[r][c];
};
const roadLike = (ch) => ch === "=" || ch === "-" || PLACE[ch] !== undefined;

// ---------------------------------------------------------------- colours
const INK = [46, 40, 58];
const LAWN = P.hueRamp(4, { hue: 96, sat: 0.44, light: [0.5, 0.66], shift: 24 });
const WOODS = P.hueRamp(4, { hue: 122, sat: 0.4, light: [0.3, 0.44], shift: 30 });
const LEAF = P.hueRamp(5, { hue: 128, sat: 0.5, light: [0.2, 0.58], shift: 50 });
const LEAF2 = P.hueRamp(5, { hue: 100, sat: 0.52, light: [0.26, 0.64], shift: 40 });
const WATER = P.hueRamp(5, { hue: 204, sat: 0.56, light: [0.44, 0.74], shift: 26 });
const SAND = [228, 208, 152], SAND_DARK = [204, 180, 124];
const STREET = [174, 176, 190], STREET_EDGE = [124, 126, 146], DASH = [240, 240, 244];
const HIGHWAY = [100, 104, 124], HIGHWAY_EDGE = [68, 70, 90], YELLOW = [246, 204, 84];
const BLUE = [72, 130, 220], PINK = [244, 132, 160], MINT = [126, 214, 184], CREAM = [252, 244, 226];
const SPOT_COLOUR = { U: [72, 100, 200], D: [226, 130, 60], B: [206, 66, 78], E: [40, 160, 150], S: [160, 100, 190], H: [244, 132, 160], R: [72, 130, 220] };

const mixCol = (a, b, t) => P.mix(typeof a === "number" ? P.unpack(a) : a, typeof b === "number" ? P.unpack(b) : b, t);
const shade = (b, x, y, amount = 0.28) => { const c = b.get(x, y); if (c >>> 24) b.pset(x, y, mixCol(c, [30, 34, 66], amount)); };

// ---------------------------------------------------------------- the world
const world = new P.Buf((COLS + 2 * MX) * T, (ROWS + 2 * MY) * T);
world.ox = -MX * T; world.oy = -MY * T;
const X0 = world.ox, X1 = world.ox + world.w, Y0 = world.oy, Y1 = world.oy + world.h;

// --- ground: lawn, woods floor and water, with borders that wobble a little ---
const groundAt = (x, y) => {
  const wx = (P.fbm(x * 0.11, y * 0.11, 2, 31) - 0.5) * 7, wy = (P.fbm(x * 0.11, y * 0.11, 2, 32) - 0.5) * 7;
  const ch = tile(Math.floor((y + wy) / T), Math.floor((x + wx) / T));
  return ch === "~" ? "water" : ch === "T" ? "woods" : "lawn";
};
for (let y = Y0; y < Y1; y++)
  for (let x = X0; x < X1; x++) {
    const kind = groundAt(x, y);
    if (kind === "water") {
      const nearLand = [[0, -1], [0, 1], [-1, 0], [1, 0], [0, -2], [0, 2], [-2, 0], [2, 0]].findIndex(([dx, dy]) => groundAt(x + dx, y + dy) !== "water");
      if (nearLand >= 0 && nearLand < 4) { world.pset(x, y, nearLand === 0 ? WATER[0] : WATER[4]); continue; }   // dark under the far bank, foam elsewhere
      let k = P.band(P.fbm(x * 0.05, y * 0.16, 3, 5), 3, x, y, 0.2) + 1;
      if (nearLand >= 4) k = Math.min(3, k + 1);
      if (P.hash(Math.floor(x / 5), y, 9) > 0.93 && P.fbm(x * 0.05, y * 0.16, 3, 5) > 0.5) k = 4;               // short glints
      world.pset(x, y, WATER[k]);
    } else {
      const pal = kind === "woods" ? WOODS : LAWN;
      let k = P.band(P.fbm(x * 0.06, y * 0.08, 3, kind === "woods" ? 12 : 3), 3, x, y, 0.2) + (kind === "woods" ? 0 : 1);
      if (P.hash(x, y, 6) > 0.955 && P.hash(x, y - 1, 6) <= 0.955) k = Math.max(0, k - 1);                       // grass tufts
      world.pset(x, y, pal[Math.min(3, k)]);
    }
  }

// --- roads: build a mask first, then fill, then outline, then paint the markings ---
const road = new Uint8Array(world.w * world.h);            // 0 none, 1 street, 2 highway
const ri = (x, y) => (y - Y0) * world.w + (x - X0);
const inWorld = (x, y) => x >= X0 && x < X1 && y >= Y0 && y < Y1;
const fillRoad = (xa, ya, xb, yb, kind) => { for (let y = ya; y < yb; y++) for (let x = xa; x < xb; x++) if (inWorld(x, y)) road[ri(x, y)] = Math.max(road[ri(x, y)], kind); };
const arms = (r, c) => [[-1, 0], [0, 1], [1, 0], [0, -1]].map(([dr, dc]) => roadLike(tile(r + dr, c + dc)));
for (let r = -MY; r < ROWS + MY; r++)
  for (let c = -MX; c < COLS + MX; c++) {
    const ch = tile(r, c);
    if (!roadLike(ch)) continue;
    const x = c * T, y = r * T;
    if (ch === "=") { fillRoad(x, y, x + T, y + T, 2); continue; }
    const [up, right, down, left] = arms(r, c);
    fillRoad(x + 3, y + 3, x + 13, y + 13, 1);
    if (up) fillRoad(x + 3, y, x + 13, y + 3, 1);
    if (down) fillRoad(x + 3, y + 13, x + 13, y + T, 1);
    if (left) fillRoad(x, y + 3, x + 3, y + 13, 1);
    if (right) fillRoad(x + 13, y + 3, x + T, y + 13, 1);
  }
for (let y = Y0; y < Y1; y++)
  for (let x = X0; x < X1; x++) {
    const kind = road[ri(x, y)];
    if (!kind) continue;
    const edge = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) => inWorld(x + dx, y + dy) && !road[ri(x + dx, y + dy)]);
    const grain = P.fbm(x * 0.3, y * 0.3, 2, 40) > 0.62 ? 0.06 : 0;
    world.pset(x, y, edge ? (kind === 2 ? HIGHWAY_EDGE : STREET_EDGE) : mixCol(kind === 2 ? HIGHWAY : STREET, INK, grain));
  }
for (let r = -MY; r < ROWS + MY; r++)
  for (let c = -MX; c < COLS + MX; c++) {
    const ch = tile(r, c);
    if (ch !== "=" && ch !== "-") continue;
    const [up, right, down, left] = arms(r, c), x = c * T, y = r * T;
    const across = (left || right) && !(up || down), along = (up || down) && !(left || right);
    if (!across && !along) continue;                      // junctions get no markings
    for (let k = 0; k < T; k++) {
      const dash = (k + 2) % 8 < 4;
      const put = (offset, colour) => (across ? world.pset(x + k, y + offset, colour) : world.pset(x + offset, y + k, colour));
      if (ch === "-") { if (dash) put(8, DASH); continue; }
      put(7, YELLOW); put(8, YELLOW);                      // highway: solid centre, dashed lanes
      if (dash) { put(3, DASH); put(12, DASH); }
    }
  }

// ---------------------------------------------------------------- things that stand on the ground
const things = [];                                         // {y, draw}
const blocked = new Set();                                 // tiles reserved for landmarks
const block = (r, c) => blocked.add(r + "," + c);

function drawTree(b, x, base, size, pal, seed) {
  const r = P.rng(seed);
  for (let dy = -2; dy <= 2; dy++) for (let dx = -size; dx <= size + 3; dx++) if (((dx - 1.5) / (size + 1.5)) ** 2 + (dy / 2.4) ** 2 <= 1) shade(b, x + dx, base + dy);
  b.rect(x - 1, base - 4, x + 1, base + 1, [96, 70, 56]); b.pset(x - 1, base - 3, [124, 94, 70]);
  const top = base - size - 3;
  const blobs = [[0, top, size], [-size * 0.62, top + 2 + r() * 2, size * 0.72], [size * 0.62, top + 1 + r() * 2, size * 0.76], [(r() - 0.5) * 3, top - size * 0.45, size * 0.66]];
  const inside = (px, py) => blobs.some(([cx, cy, rr]) => (px - x - cx) ** 2 + (py - cy) ** 2 <= rr * rr);
  for (let py = top - size - 2; py <= base - 2; py++)
    for (let px = x - size * 2; px <= x + size * 2; px++) {
      if (!inside(px, py)) continue;
      let light = -1;
      for (const [cx, cy, rr] of blobs) { const dx = (px - x - cx) / rr, dy = (py - cy) / rr; if (dx * dx + dy * dy <= 1) light = Math.max(light, 0.52 - 0.34 * dx - 0.46 * dy); }
      let k = P.band(P.clamp(light), pal.length - 1, px, py, 0.22) + 1;
      if (!inside(px + 1, py) || !inside(px, py + 1)) k = 0;                  // dark edge on the shadow side
      b.pset(px, py, pal[Math.min(pal.length - 1, k)]);
    }
}

// A box-shaped building seen from the front and a little above: a roof on top of a wall.
function drawBuilding(b, o) {
  const { x, base, w, wallH, roofH } = o, top = base - wallH - roofH;
  for (let y = top + 4; y <= base + 1; y++) for (let k = 0; k < 4; k++) shade(b, x + w + k, y + (k > 1 ? 1 : 0), 0.3 - k * 0.05);   // shadow to the right
  for (let k = 0; k < w + 2; k++) shade(b, x + k + 1, base + 1, 0.24);
  b.rect(x, top, x + w, top + roofH, o.roof); b.rect(x, top, x + w, top + 1, mixCol(o.roof, [255, 255, 255], 0.3));
  b.rect(x, top + roofH - 1, x + w, top + roofH, mixCol(o.roof, INK, 0.3));
  if (o.ridge) b.rect(x + 1, top + Math.floor(roofH / 2), x + w - 1, top + Math.floor(roofH / 2) + 1, mixCol(o.roof, [255, 255, 255], 0.22));
  b.rect(x, top + roofH, x + w, base, o.wall); b.rect(x + w - 2, top + roofH, x + w, base, mixCol(o.wall, INK, 0.16));
  const glass = o.glass || [150, 204, 232];
  for (const [wx, wy, ww, wh] of o.windows || []) { b.rect(x + wx, top + roofH + wy, x + wx + ww, top + roofH + wy + wh, glass); b.pset(x + wx, top + roofH + wy, [236, 248, 252]); }
  if (o.door) b.rect(x + o.door[0], base - o.door[1], x + o.door[0] + o.door[2], base, o.doorCol || [110, 76, 60]);
  if (o.awning) for (let k = 0; k < o.awning[1]; k++) { b.rect(x + o.awning[0] + k, top + roofH + o.awning[2], x + o.awning[0] + k + 1, top + roofH + o.awning[2] + 2, k % 4 < 2 ? o.awning[3] : CREAM); }
  for (let k = -1; k <= w; k++) { b.pset(x + k, top - 1, INK); b.pset(x + k, base, INK); }
  for (let y = top - 1; y <= base; y++) { b.pset(x - 1, y, INK); b.pset(x + w, y, INK); }
}
const windowGrid = (w, wallH, cols, rows, ww = 2, wh = 2) => {
  const out = [], gx = (w - cols * ww) / (cols + 1), gy = (wallH - 3 - rows * wh) / (rows + 1);
  for (let i = 0; i < cols; i++) for (let j = 0; j < rows; j++) out.push([Math.round(gx + i * (ww + gx)), Math.round(1 + gy + j * (wh + gy)), ww, wh]);
  return out;
};

function drawCone(b, x, y, tint = PINK) {                                // a small ice cream cone sign, tip at (x, y)
  for (let k = 0; k < 5; k++) b.rect(x - Math.floor(k / 2) - (k > 2 ? 1 : 0), y - k, x + Math.floor(k / 2) + 1 + (k > 2 ? 1 : 0), y - k + 1, k % 2 ? [226, 170, 96] : [204, 144, 76]);
  for (let dy = -4; dy <= 0; dy++) for (let dx = -3; dx <= 3; dx++) if (dx * dx + (dy + 1.5) * (dy + 1.5) * 1.6 <= 9.5) b.pset(x + dx, y - 5 + dy, dy < -2 && dx < 1 ? mixCol(tint, [255, 255, 255], 0.45) : tint);
  b.pset(x, y - 10, [206, 66, 78]);
}

// --- landmarks, each placed by hand next to its own road tile ---
const px = (c) => c * T, py = (r) => r * T;
const HOUSE_WALLS = [[250, 236, 204], [236, 214, 170], [208, 226, 240], [246, 208, 204], [226, 238, 208]];
const HOUSE_ROOFS = [[196, 92, 78], [120, 132, 164], [150, 106, 84], [88, 150, 150], [214, 150, 80]];

{ // Duke campus: a stone chapel with a tower, on the tiles north of its stop
  const [r, c] = where.U; block(r - 1, c); block(r - 1, c + 1); block(r - 1, c + 2);
  const stone = [188, 182, 172], slate = [116, 122, 146], base = py(r) - 1;
  things.push({ y: base, draw: (b) => {
    drawBuilding(b, { x: px(c) + 12, base, w: 26, wallH: 9, roofH: 7, wall: stone, roof: slate, ridge: true, windows: [[3, 2, 2, 5], [8, 2, 2, 5], [13, 2, 2, 5], [18, 2, 2, 5]], glass: [92, 116, 190] });
    drawBuilding(b, { x: px(c) + 2, base, w: 9, wallH: 20, roofH: 2, wall: stone, roof: [150, 144, 138], windows: [[3, 3, 3, 6], [3, 12, 3, 4]], glass: [92, 116, 190], door: [3, 4, 3] });
    for (let k = 0; k < 5; k++) { b.rect(px(c) + 2 + k, base - 23 - k * 2, px(c) + 11 - k, base - 21 - k * 2, slate); b.pset(px(c) + 1 + k, base - 22 - k * 2, INK); b.pset(px(c) + 11 - k, base - 22 - k * 2, INK); b.pset(px(c) + 1 + k, base - 23 - k * 2, INK); b.pset(px(c) + 11 - k, base - 23 - k * 2, INK); }
    b.pset(px(c) + 6, base - 33, INK); b.pset(px(c) + 6, base - 34, INK);
  } });
}
{ // Downtown: taller flat-roofed buildings on the four corners of the crossroads
  const [r, c] = where.D;
  const blocks = [[r - 1, c - 2, 13, 14, [186, 96, 82], 2, 3], [r - 1, c - 1, 11, 18, [112, 150, 190], 2, 4], [r - 1, c + 1, 12, 16, [214, 180, 130], 2, 3], [r - 1, c + 2, 12, 12, [120, 168, 160], 2, 2],
                  [r + 1, c - 2, 12, 12, [214, 180, 130], 2, 2], [r + 1, c - 1, 12, 15, [186, 96, 82], 2, 3], [r + 1, c + 1, 13, 17, [130, 126, 170], 3, 4], [r + 1, c + 2, 11, 12, [112, 150, 190], 2, 2]];
  for (const [br, bc, w, wallH, wall, cols, rows] of blocks) {
    block(br, bc);
    things.push({ y: py(br) + 15, draw: (b) => drawBuilding(b, { x: px(bc) + 2, base: py(br) + 15, w, wallH, roofH: 3, wall, roof: mixCol(wall, INK, 0.35), windows: windowGrid(w, wallH, cols, rows), door: [Math.floor(w / 2) - 1, 3, 2] }) });
  }
}
{ // The ballpark: a field with a diamond and a curve of stands, south-west of its stop
  const [r, c] = where.B; for (let dr = 0; dr < 3; dr++) for (let dc = -3; dc < 0; dc++) block(r + dr, c + dc);
  const cx = px(c) - 22, cy = py(r) + 26;
  things.push({ y: py(r) - 100, draw: (b) => {                       // flat on the ground, so drawn before everything else
    for (let y = cy - 24; y <= cy + 24; y++) for (let x = cx - 26; x <= cx + 26; x++) {
      const dx = x - cx, dy = y - cy, d = Math.hypot(dx, dy * 1.08);
      if (d > 24) continue;
      const ang = Math.atan2(dy, dx);                                  // home plate is toward the bottom left
      const behindPlate = ang > 0.35 && ang < 2.8;
      if (d > 20) { b.pset(x, y, behindPlate ? ((Math.round(d) + Math.floor(ang * 6)) % 2 ? [92, 120, 200] : [66, 92, 170]) : [44, 96, 70]); continue; }
      if (d > 19) { b.pset(x, y, INK); continue; }
      b.pset(x, y, (Math.floor((dx + dy + 60) / 4) % 2) ? [112, 188, 96] : [98, 174, 88]);     // mown stripes
    }
    const hx = cx, hy = cy + 12;                                       // home plate
    for (let k = 0; k <= 9; k++) for (let j = -k; j <= k; j++) { b.pset(hx + j, hy - k, [214, 170, 112]); if (k < 9) b.pset(hx + j, hy - 18 + k, [214, 170, 112]); }
    for (let k = 1; k <= 5; k++) for (let j = -k + 1; j <= k - 1; j++) { b.pset(hx + j, hy - 3 - k, [112, 188, 96]); b.pset(hx + j, hy - 15 + k, [112, 188, 96]); }
    for (const [bx, by] of [[hx, hy], [hx + 8, hy - 9], [hx, hy - 17], [hx - 8, hy - 9]]) { b.rect(bx - 1, by - 1, bx + 1, by + 1, CREAM); }
    b.rect(hx - 1, hy - 10, hx + 1, hy - 8, [214, 170, 112]);
    for (let a = 0; a < 80; a++) { const t = a / 80 * Math.PI * 2; b.pset(cx + Math.cos(t) * 24.5, cy + Math.sin(t) * 22.8, INK); }
    for (const [lx, ly] of [[cx - 22, cy - 16], [cx + 22, cy - 16]]) { b.rect(lx, ly - 9, lx + 1, ly + 1, [90, 92, 110]); b.rect(lx - 2, ly - 11, lx + 3, ly - 9, [252, 240, 170]); }
  } });
}
{ // Southpoint Mall: one long low building with awnings, west of its stop
  const [r, c] = where.S; for (let dc = -4; dc < 0; dc++) { block(r, c + dc); block(r + 1, c + dc); }
  const base = py(r) + 22;
  things.push({ y: base, draw: (b) => {
    drawBuilding(b, { x: px(c) - 62, base, w: 58, wallH: 11, roofH: 12, wall: [240, 224, 200], roof: [176, 148, 196], windows: [[4, 5, 6, 4], [14, 5, 6, 4], [38, 5, 6, 4], [48, 5, 6, 4]], door: [25, 6, 8], doorCol: [96, 150, 190], awning: [2, 54, 2, [206, 66, 78]] });
    b.rect(px(c) - 42, base - 27, px(c) - 24, base - 22, [160, 100, 190]); for (let k = 0; k < 4; k++) b.rect(px(c) - 40 + k * 4, base - 26, px(c) - 38 + k * 4, base - 23, CREAM);
    for (let k = -1; k <= 18; k++) { b.pset(px(c) - 42 + k, base - 28, INK); } b.rect(px(c) - 43, base - 28, px(c) - 42, base - 22, INK); b.rect(px(c) - 24, base - 28, px(c) - 23, base - 22, INK);
  } });
}
{ // The depot: a small garage with a striped awning and a cone on the roof, east of its stop
  const [r, c] = where.H; block(r, c + 1); block(r, c + 2); block(r - 1, c + 1); block(r - 1, c + 2);
  const base = py(r) + 14;
  things.push({ y: base, draw: (b) => {
    drawBuilding(b, { x: px(c) + 19, base, w: 26, wallH: 11, roofH: 8, wall: CREAM, roof: MINT, windows: [[17, 4, 5, 4]], door: [3, 8, 11], doorCol: [150, 156, 176], awning: [1, 24, 0, PINK] });
    for (let k = 0; k < 3; k++) b.rect(px(c) + 22, base - 7 + k * 2, px(c) + 33, base - 6 + k * 2, [120, 126, 150]);
    drawCone(b, px(c) + 36, base - 20);
  } });
}
{ // The rival's depot: the same garage in blue, east of its stop
  const [r, c] = where.R; block(r, c + 1); block(r, c + 2); block(r - 1, c + 1); block(r - 1, c + 2);
  const base = py(r) + 14;
  things.push({ y: base, draw: (b) => {
    drawBuilding(b, { x: px(c) + 19, base, w: 26, wallH: 11, roofH: 8, wall: CREAM, roof: [96, 120, 190], windows: [[17, 4, 5, 4]], door: [3, 8, 11], doorCol: [150, 156, 176], awning: [1, 24, 0, BLUE] });
    for (let k = 0; k < 3; k++) b.rect(px(c) + 22, base - 7 + k * 2, px(c) + 33, base - 6 + k * 2, [120, 126, 150]);
    drawCone(b, px(c) + 36, base - 20, BLUE);
  } });
}
{ // Eno River: a sandy bank, a dock, two umbrellas and a canoe
  const [r, c] = where.E; block(r, c - 1); block(r, c + 1); block(r + 1, c - 1); block(r + 1, c + 1);
  const cx = px(c) + 8, cy = py(r) + 8;
  things.push({ y: py(r) - 100, draw: (b) => {
    for (let y = cy - 13; y <= cy + 16; y++) for (let x = cx - 24; x <= cx + 24; x++) {
      const d = ((x - cx) / 24) ** 2 + ((y - cy - 2) / 14) ** 2 + (P.fbm(x * 0.2, y * 0.2, 2, 8) - 0.5) * 0.5;
      if (d < 1 && !road[ri(x, y)]) b.pset(x, y, d > 0.8 ? SAND_DARK : (P.hash(x, y, 3) > 0.94 ? SAND_DARK : SAND));
    }
    for (let y = cy - 30; y < cy - 9; y++) { b.rect(cx + 14, y, cx + 19, y + 1, y % 3 ? [176, 128, 84] : [140, 98, 66]); b.pset(cx + 13, y, INK); b.pset(cx + 19, y, INK); }
    for (let k = 0; k < 13; k++) { const w = Math.round(2.4 * Math.sin((k / 12) * Math.PI)); b.rect(cx - 14 + k, cy - 24 - w, cx - 13 + k, cy - 23 + w, [246, 204, 84]); }
    b.rect(cx - 12, cy - 24, cx - 3, cy - 23, [200, 150, 60]);
  } });
  for (const [ux, uy, colour] of [[cx - 13, cy + 5, [206, 66, 78]], [cx + 12, cy + 9, [72, 100, 200]]])
    things.push({ y: uy + 3, draw: (b) => {
      for (let dy = -2; dy <= 2; dy++) for (let dx = -4; dx <= 4; dx++) if (dx * dx + dy * dy * 2.6 <= 17) shade(b, ux + dx + 2, uy + 3 + dy * 0.5, 0.22);
      b.rect(ux, uy - 5, ux + 1, uy + 3, [120, 96, 80]);
      for (let dy = -4; dy <= 0; dy++) for (let dx = -5; dx <= 5; dx++) if (dx * dx + dy * dy * 2.2 <= 27) b.pset(ux + dx, uy - 5 + dy, (Math.floor((dx + 6) / 2) % 2) ? colour : CREAM);
      for (let dx = -5; dx <= 5; dx++) b.pset(ux + dx, uy - 4, INK);
    } });
}

// --- houses and trees everywhere else ---
for (let r = -MY; r < ROWS + MY; r++)
  for (let c = -MX; c < COLS + MX; c++) {
    const ch = tile(r, c), key = r + "," + c;
    if (blocked.has(key)) continue;
    if (ch === "T") {
      for (let k = 0; k < 2; k++) {
        const x = px(c) + 3 + k * 8 + Math.floor(P.hash(r, c, 20 + k) * 4), y = py(r) + 7 + k * 6 + Math.floor(P.hash(r, c, 30 + k) * 4);
        if (road[ri(Math.min(X1 - 1, x), Math.min(Y1 - 1, y))] || groundAt(x, y) === "water") continue;
        const size = 4 + Math.floor(P.hash(r, c, 40 + k) * 3), pal = P.hash(r, c, 50 + k) > 0.3 ? LEAF : LEAF2;
        things.push({ y, draw: (b) => drawTree(b, x, y, size, pal, r * 131 + c * 17 + k) });
      }
    } else if (ch === ".") {
      const pick = P.hash(r, c, 60);
      if (pick < 0.42) {
        const x = px(c) + 2 + Math.floor(P.hash(r, c, 61) * 3), base = py(r) + 13 + Math.floor(P.hash(r, c, 62) * 2);
        const wall = HOUSE_WALLS[Math.floor(P.hash(r, c, 63) * 5)], roofCol = HOUSE_ROOFS[Math.floor(P.hash(r, c, 64) * 5)];
        things.push({ y: base, draw: (b) => drawBuilding(b, { x, base, w: 11, wallH: 5, roofH: 6, wall, roof: roofCol, ridge: true, windows: [[1, 1, 2, 2], [8, 1, 2, 2]], door: [5, 3, 2] }) });
      } else if (pick < 0.62) {
        const x = px(c) + 5 + Math.floor(P.hash(r, c, 65) * 6), y = py(r) + 9 + Math.floor(P.hash(r, c, 66) * 5);
        things.push({ y, draw: (b) => drawTree(b, x, y, 3 + Math.floor(P.hash(r, c, 67) * 2), LEAF2, r * 77 + c * 5) });
      }
    }
  }
// Coloured parking pads on each stop, so they read as places to pull in.
for (const ch of Object.keys(where)) {
  const [r, c] = where[ch];
  things.push({ y: py(r) - 99, draw: (b) => { b.rect(px(c) + 4, py(r) + 4, px(c) + 12, py(r) + 12, mixCol(SPOT_COLOUR[ch], CREAM, 0.35)); for (let k = 4; k < 12; k++) { b.pset(px(c) + k, py(r) + 4, SPOT_COLOUR[ch]); b.pset(px(c) + k, py(r) + 11, SPOT_COLOUR[ch]); b.pset(px(c) + 4, py(r) + k, SPOT_COLOUR[ch]); b.pset(px(c) + 11, py(r) + k, SPOT_COLOUR[ch]); } } });
}
things.sort((a, b) => a.y - b.y).forEach((t) => t.draw(world));

// ---------------------------------------------------------------- the truck
// Adds room above a sprite and stands an ice cream cone on its roof.
function withCone(sprite, x, roofY, tint) {
  const out = new P.Buf(sprite.w, sprite.h + 9);
  out.sprite(sprite, 0, 9);
  drawCone(out, x, 9 + roofY, tint);
  for (let y = 0; y < 9 + roofY; y++) for (let k = 0; k < out.w; k++) {      // dark rim around the cone
    if (out.get(k, y) >>> 24) continue;
    if ([[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) => { const c = out.get(k + dx, y + dy); return (c >>> 24) && c !== P.col(INK); })) out.pset(k, y, INK);
  }
  return out;
}
function truckSide(tint) {
  const b = new P.Buf(24, 17), body = CREAM, dark = [222, 210, 196];
  b.rect(1, 5, 23, 13, body); b.rect(18, 6, 23, 13, body); b.rect(1, 12, 23, 13, dark);
  b.rect(1, 10, 23, 12, tint);                                      // stripe
  b.rect(17, 6, 22, 10, [150, 204, 232]); b.pset(17, 6, [236, 248, 252]); b.pset(18, 6, [236, 248, 252]);   // windscreen
  b.rect(4, 6, 13, 10, [70, 62, 88]); b.rect(5, 7, 12, 9, [112, 104, 134]);                                   // serving hatch
  for (let k = 0; k < 11; k++) b.rect(3 + k, 4, 4 + k, 6, k % 4 < 2 ? tint : CREAM);                           // awning
  b.rect(22, 11, 24, 12, [252, 226, 120]);                           // headlight
  for (const wx of [6, 18]) { for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) if (dx * dx + dy * dy <= 5) b.pset(wx + dx, 14 + dy, INK); b.pset(wx, 14, [170, 170, 186]); }
  return withCone(P.outline(b, INK), 10, 6, tint);
}
function truckFront(back, tint) {
  const b = new P.Buf(16, 17), body = CREAM;
  b.rect(1, 4, 15, 14, body); b.rect(1, 11, 15, 13, tint);
  if (!back) { b.rect(3, 5, 13, 10, [150, 204, 232]); b.rect(3, 5, 6, 6, [236, 248, 252]); b.rect(2, 13, 4, 14, [252, 226, 120]); b.rect(12, 13, 14, 14, [252, 226, 120]); b.rect(6, 13, 10, 14, [150, 150, 170]); }
  else { b.rect(4, 5, 12, 11, [236, 228, 212]); b.rect(8, 5, 9, 11, [200, 190, 176]); b.rect(2, 13, 4, 14, [206, 66, 78]); b.rect(12, 13, 14, 14, [206, 66, 78]); }
  b.rect(1, 14, 4, 16, INK); b.rect(12, 14, 15, 16, INK);
  for (let k = 0; k < 14; k++) b.rect(1 + k, 3, 2 + k, 4, k % 4 < 2 ? tint : CREAM);
  return withCone(P.outline(b, INK), 9, 5, tint);
}
// Small cars for game-day traffic, and a striped barrier for road works.
function carSide(colour) {
  const b = new P.Buf(12, 7);
  b.rect(0, 2, 12, 5, colour); b.rect(2, 0, 9, 2, colour); b.rect(3, 1, 5, 2, [190, 226, 240]); b.rect(6, 1, 8, 2, [190, 226, 240]);
  b.rect(0, 4, 12, 5, mixCol(colour, INK, 0.25)); b.rect(11, 3, 12, 4, [252, 226, 120]);
  b.rect(2, 5, 4, 7, INK); b.rect(8, 5, 10, 7, INK);
  return P.outline(b, INK);
}
function carFront(colour) {
  const b = new P.Buf(8, 8);
  b.rect(0, 2, 8, 7, colour); b.rect(1, 0, 7, 2, colour); b.rect(2, 1, 6, 3, [190, 226, 240]); b.rect(0, 5, 8, 6, mixCol(colour, INK, 0.25));
  b.rect(0, 4, 2, 5, [252, 226, 120]); b.rect(6, 4, 8, 5, [252, 226, 120]); b.rect(0, 7, 2, 8, INK); b.rect(6, 7, 8, 8, INK);
  return P.outline(b, INK);
}
function barrier() {
  const b = new P.Buf(14, 9);
  for (let k = 0; k < 14; k++) for (let j = 0; j < 4; j++) b.pset(k, 1 + j, (k + j) % 6 < 3 ? [244, 150, 60] : CREAM);
  b.rect(1, 5, 3, 9, [120, 124, 146]); b.rect(11, 5, 13, 9, [120, 124, 146]); b.rect(6, 0, 8, 1, [252, 226, 120]);
  return P.outline(b, INK);
}
const TRUCK = { right: truckSide(PINK), down: truckFront(false, PINK), up: truckFront(true, PINK) };
const RIVAL = { right: truckSide(BLUE), down: truckFront(false, BLUE), up: truckFront(true, BLUE) };

// ---------------------------------------------------------------- write the game files
// All sprites go on one sheet, one per 32x32 cell, each standing on the bottom middle of its cell.
const CAR_COLOURS = [[206, 66, 78], [72, 100, 200], [246, 204, 84]];
const sprites = { truck_right: TRUCK.right, truck_down: TRUCK.down, truck_up: TRUCK.up, rival_right: RIVAL.right, rival_down: RIVAL.down, rival_up: RIVAL.up, barrier: barrier() };
CAR_COLOURS.forEach((col, i) => { sprites[`car_side_${i}`] = carSide(col); sprites[`car_front_${i}`] = carFront(col); });
const CELL = 32, names = Object.keys(sprites);
const cells = names.map((name) => { const c = new P.Buf(CELL, CELL), s = sprites[name]; c.sprite(s, Math.floor((CELL - s.w) / 2), CELL - s.h); return c; });
fs.mkdirSync("assets", { recursive: true });
P.save(world, "assets/world.png");
P.save(P.pack(cells, { cols: 5 }), "assets/sprites.png");
const rgb = (c) => (typeof c === "number" ? P.unpack(c) : c);
fs.writeFileSync("assets/art.json", JSON.stringify({
  tile: T, margin_x: MX, margin_y: MY,                    // the world image has this many extra tiles on each side
  sprite_cell: CELL, sprite_cols: 5, sprites: names,
  place_colour: Object.fromEntries(Object.keys(where).map((ch) => [PLACE[ch], SPOT_COLOUR[ch]])),
  minimap: { "=": [100, 104, 124], "-": [226, 222, 214], ".": [150, 204, 120], T: [86, 150, 96], "~": [112, 178, 226] },
  ui: { ink: INK, pink: PINK, blue: [120, 170, 250], mint: MINT, cream: CREAM, panel: [52, 44, 78], box: [72, 62, 104], dim: [170, 160, 196], yellow: YELLOW, red: [236, 96, 96], orange: [244, 150, 60] },
}, null, 1));

// ---------------------------------------------------------------- preview sheets (for looking at, not for the game)
fs.mkdirSync("art/preview", { recursive: true });
const onGrass = (buf) => { const o = new P.Buf(buf.w, buf.h); o.rect(0, 0, o.w, o.h, STREET); o.sprite(buf, 0, 0); return o; };
P.save(P.sheet([
  { buf: P.crop(world, MX * T - 16, MY * T - 16, COLS * T + 32, ROWS * T + 32), label: "THE WHOLE MAP 2X", scale: 2 },
  { buf: onGrass(P.pack(cells, { cols: 10 })), label: "SPRITES 4X: TRUCK RIGHT / TOWARD YOU / AWAY, BARRIER, CARS", scale: 4 },
], { cols: 1 }), "art/preview/town_world.png");
console.log("saved assets/world.png", world.w + "x" + world.h, "and", names.length, "sprites");
