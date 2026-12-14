// Pixel art for the game's menus and panels: upgrade icons, stars, medals, the logo.
// Made with the codixel skill, the same way as town_art.js.
//
// Run from the project folder:  node art/src/ui_art.js
// Writes assets/ui.png (one sheet, clear background) and assets/ui.json
// ({"sprites": {name: [x, y, w, h]}}), plus preview sheets in .studio/shots/art/.
//
// How the small icons are drawn: each one is a little picture typed as text,
// 14 letters wide and 14 tall, where every letter stands for one colour
// (see KEY below; "." is see-through). P.outline then wraps a one-pixel dark
// edge around it, which makes the finished icon 16x16. The light always
// comes from the top left: light letters sit top/left, dark ones bottom/right.
const P = require(process.env.HOME + "/.claude/skills/codixel/core/pixel.js");
const fs = require("fs");

// ---------------------------------------------------------------- colours
const INK = [46, 40, 58], PANEL = [52, 44, 78], LAWN = [150, 204, 120];
const PINK = [244, 132, 160], BLUE = [72, 130, 220], MINT = [126, 214, 184], CREAM = [252, 244, 226];
const YELLOW = [246, 204, 84], RED = [236, 96, 96], ORANGE = [244, 150, 60];
const KEY = {
  "#": INK,
  p: PINK, P: [255, 196, 208], q: [204, 92, 128],                    // pink, its highlight, its shade
  b: BLUE, B: [120, 170, 250], n: [48, 92, 172], N: [176, 208, 255],
  m: MINT, M: [186, 240, 216], T: [78, 164, 144],
  c: CREAM, C: [222, 206, 186], w: [255, 255, 255],
  y: YELLOW, Y: [255, 236, 156], g: [208, 150, 52], G: [168, 110, 40],
  o: ORANGE, O: [255, 196, 120], f: [200, 106, 40],
  r: RED, h: [255, 156, 148], R: [184, 60, 76],
  s: [188, 194, 212], S: [234, 238, 246], d: [128, 134, 160], D: [96, 100, 130],
  z: [212, 134, 84], Z: [244, 184, 136], x: [160, 92, 60], X: [124, 68, 50],
  k: [72, 62, 104], K: [116, 104, 156], j: [58, 50, 88],
  e: [112, 188, 96], E: [34, 92, 78], l: [60, 150, 110],
  u: [164, 112, 80], U: [204, 150, 108], v: [112, 74, 60],
  a: [150, 204, 232],
};

// Turn rows of letters into a picture. Every row must be the same length.
function art(rows, name = "?") {
  const w = rows[0].length, b = new P.Buf(w, rows.length);
  rows.forEach((row, y) => {
    if (row.length !== w) throw new Error(`${name}: row ${y} is ${row.length} wide, not ${w}`);
    [...row].forEach((ch, x) => {
      if (ch === ".") return;
      if (!KEY[ch]) throw new Error(`${name}: no colour for "${ch}"`);
      b.pset(x, y, KEY[ch]);
    });
  });
  return b;
}
// Swap letters for other letters, to make the same shape in other colours.
const recolour = (rows, swaps) => rows.map((row) => [...row].map((ch) => swaps[ch] || ch).join(""));

// ---------------------------------------------------------------- the icons (14x14 before the outline)
const ICONS = {};

ICONS.icon_gps = [          // a red map pin standing on a folded map
  "....hrrrr.....",
  "...hrrrrrR....",
  "...rrwwrrR....",
  "...rrwwrrR....",
  "...rrrrrrR....",
  "....rrrrR.....",
  "cccc#rrR#ccccc",
  "ceec#rrR#Ceeec",
  "ceecC#R#cCeecc",
  "ccccCc#ccCcccc",
  "cbbcCccccCccbc",
  "ccbbCbbccCcbbc",
  "cccbbbcccCbbcc",
  "CCCCCCCCCCCCCC",
];
ICONS.icon_astar = [        // a grid with walls, a path around them, and a star at the goal
  "ccccCcccc#y#cc",
  "ccccCccc#yyyyy",
  "ccccCcccc#yyy#",
  "ccccCccc#yy#yy",
  "CCCCCCCCC##pp#",
  "kkkkCkkkkCcppc",
  "kkkkCkkkkCcppc",
  "kkkkCkkkkCcppc",
  "kkkkCkkkkCcppc",
  "CCCCCCCCCCCppC",
  "ccccCccccCcppc",
  "cmmpppppppppqc",
  "cmmppppppppqqc",
  "ccccCccccCcccc",
];
ICONS.icon_almanac = [      // an old brown book with a gold sun on the cover and a red ribbon
  ".UUUUUUUUUUUU.",
  "vUuuuuuuuuuuuv",
  "vuyyyyyyyyyyuv",
  "vuyuuuuuuuuyuv",
  "vuyuuuyyuuuyuv",
  "vuyuuyYyyuuyuv",
  "vuyuuyyyyuuyuv",
  "vuyuuuyyuuuyuv",
  "vuyuuuuuuuuyuv",
  "vuyyyyyyyyyyuv",
  "vuuuuuuuuuuuuv",
  "vvvvvvvvvvvvvv",
  "vccccccccrrccC",
  ".vvvvvvvvrrvv.",
];
ICONS.icon_window = [       // a window: sun in one pane, a cloud in another, grass below
  "wccccccccccccc",
  "cBBBBBccBBBBBC",
  "cByyyBccBBBBBC",
  "cyyYyyccBwwBBC",
  "cyyyyyccwwwwBC",
  "cByyyBccBBBBBC",
  "cccccccccccccC",
  "cBBBBBccBBBBBC",
  "cBBBBBccBBBBBC",
  "cBBBeeccBBBBeC",
  "ceeeeecceeeeeC",
  "ceeeeecceeeeeC",
  "cCCCCCCCCCCCCC",
  "uuuuuuuuuuuuuv",
];
ICONS.icon_chip = [         // a computer chip with gold legs and a tiny neural network printed on it
  "...y.y..y.y...",
  "...y.y..y.y...",
  "..NBBBBBBBBB..",
  "yyBwwbbbbwwnyg",
  "..Bwwbbbbwwn..",
  "yyBbbybbybbnyg",
  "..Bbbbppbbbn..",
  "..Bbbbppbbbn..",
  "yyBbbybbybbnyg",
  "..Bwwbbbbwwn..",
  "yyBwwbbbbwwnyg",
  "..bnnnnnnnnn..",
  "...g.g..g.g...",
  "...g.g..g.g...",
];
ICONS.icon_satellite = [    // a satellite: two solar panels, a gold body, an aerial and a dish
  "......rr......",
  "......dd......",
  ".....SSSs.....",
  ".....Syyd.....",
  "BBnB.Syyd.BBnB",
  "bbnb.Syyd.bbnb",
  "nnnndSyydsnnnn",
  "bbnb.Sygd.bbnb",
  "bbnb.Sggd.bbnb",
  ".....sddd.....",
  "......dd......",
  ".....cccC.....",
  "....ccccCC....",
  "...cccccCCC...",
];
ICONS.icon_thermo = [       // a thermometer with a red bulb and tick marks
  ".....wcC......",
  "....wccCC.....",
  "....wccCC.cc..",
  "....wccCC.....",
  "....wrrRC.cc..",
  "....wrrRC.....",
  "....wrrRC.cc..",
  "....wrrRC.....",
  "....wrrRC.cc..",
  "...hhrrrRR....",
  "..hhrrrrrRR...",
  "..hrrrrrrRR...",
  "..rrrrrrrRR...",
  "...rrrrRRR....",
];
ICONS.icon_brain = [        // a pink brain seen from the side, with folds and a stem
  "....PPPPppp...",
  "..PPPpqpppppp.",
  ".PPpqqpppqqppp",
  "PPppqpppqpppqp",
  "Pppppppqqpppqq",
  "Ppqqpppqppqqpq",
  "ppppqppppqpppq",
  "pqppqqppqqppqq",
  ".ppppqpppqppq.",
  "..pqqpppqqqq..",
  "....qqqppq....",
  ".......ppq....",
  "........pq....",
  "..............",
];
ICONS.icon_freezer = [      // a white chest freezer with a blue snowflake on the front
  "..............",
  "wwwwwwwwwwwwwc",
  "wccccccccccccC",
  "CCCCCCCCCdddCC",
  "##############",
  "wccccccccccccC",
  "wcBcBcBccccccC",
  "wccBBBcccmmccC",
  "wcBBBBBccccccC",
  "wccBBBcccddddC",
  "wcBcBcBccccccC",
  "wccccccccddddC",
  "CCCCCCCCCCCCCC",
  ".dd........dd.",
];
ICONS.icon_cooler = [       // a mint cool box with a cream lid and a carry handle
  "...dddddddd...",
  "..dd......dd..",
  "..d........d..",
  "wwwwwwwwwwwwwc",
  "wccccccccccccC",
  "CCCCCCCCCCCCCC",
  ".MMMMMMMMMMMm.",
  ".MmmmmmmmmmmT.",
  ".MmmwwwwwwmmT.",
  ".MmmwwwwwwmmT.",
  ".MmmmmmmmmmmT.",
  ".MmmmmmmmmmmT.",
  ".mmmmmmmmmmmT.",
  ".TTTTTTTTTTTT.",
];
ICONS.icon_engine = [       // a steel gear with an orange bolt in the middle
  ".....SSss.....",
  ".SS..Ssss..ss.",
  "SSssssssssssss",
  ".Sssssssssssd.",
  "..sss####sss..",
  "SSss#Ooo#sssss",
  "Ssss#ooo#sssdd",
  "ssss#oof#sssdd",
  "ssss#fff#sssdd",
  "..sss####ssd..",
  ".sssssssssssd.",
  "sssssssssssddd",
  ".sd..sssd..dd.",
  ".....sddd.....",
];
ICONS.star_full = [
  "......Yy......",
  "......Yy......",
  ".....YYyy.....",
  ".....Yyyy.....",
  "YYYYYYyyyyyyyy",
  ".Yyyyyyyyyyyg.",
  "..Yyyyyyyyyg..",
  "...yyyyyyyg...",
  "...yyyyyyyg...",
  "..Yyyyyyyyyg..",
  "..yyyyggyyyg..",
  ".Yyyyg..gyyyg.",
  ".yyg......gyg.",
  ".gg........gg.",
];
ICONS.star_empty = recolour(ICONS.star_full, { y: "k", Y: "K", g: "j" });
ICONS.coin = [              // a gold coin stamped with an ice cream cone
  "....YYYYyy....",
  "..YYYyyyyyyy..",
  ".YYyyyyyyyyyy.",
  ".YyyyGGGGyyyg.",
  "YYyyGggggGyyyg",
  "YyyyGggggGyyyg",
  "YyyyGGGGGGyyyg",
  "YyyyyGggGyyyyg",
  "yyyyyGggGyyygg",
  "yyyyyyGGyyyygg",
  ".yyyyyGGyyyyg.",
  ".yyyyyyyyyygg.",
  "..yyyyyyyggg..",
  "....gggggg....",
];
ICONS.lock = [              // a padlock: steel loop, gold body, dark keyhole
  "....SSSSss....",
  "...SSssssss...",
  "..SSs....ssd..",
  "..Ss......sd..",
  "..Ss......sd..",
  "..Ss......sd..",
  ".YYYYYYYYYYYy.",
  ".Yyyyyyyyyyyg.",
  ".Yyyyy##yyyyg.",
  ".Yyyy####yyyg.",
  ".Yyyyy##yyyyg.",
  ".Yyyyy##yyyyg.",
  ".yyyyyyyyyygg.",
  ".gggggggggggg.",
];
ICONS.trophy = [            // a gold cup with two handles on a dark stand
  "..YYYYYYYYyy..",
  "yyYyyyyyyyygyy",
  "y.Yyywyyyyyg.g",
  "y.Yyywyyyyyg.g",
  "yyYyyyyyyyyggg",
  "..Yyyyyyyygg..",
  "...Yyyyyygg...",
  "....yyyygg....",
  "......yg......",
  "......yg......",
  ".....Yyyg.....",
  "...uuuuuuuu...",
  "..Uuuuuuuuuv..",
  "..vvvvvvvvvv..",
];
ICONS.medal_gold = [        // a gold disc on a blue ribbon
  ".BBbb....bbnn.",
  "..BBbb..bbnn..",
  "...BBbbbbnn...",
  "....Bbbbbn....",
  "....YYYYyy....",
  "...YYyyyyyy...",
  "..YYyyyyyyyg..",
  "..YyyyGGyyyg..",
  "..YyyGggGyyg..",
  "..YyyGggGyyg..",
  "..yyyyGGyyyg..",
  "..yyyyyyyygg..",
  "...yyyyyygg...",
  "....gggggg....",
];
ICONS.medal_silver = recolour(ICONS.medal_gold, { y: "s", Y: "S", g: "d", G: "D" });
ICONS.medal_bronze = recolour(ICONS.medal_gold, { y: "z", Y: "Z", g: "x", G: "X" });
ICONS.sound_on = [          // a loudspeaker with two sound waves
  "..............",
  ".....cc.......",
  "....ccC...m...",
  "...cccC....m..",
  "ccccccC.m...m.",
  "ccccccC..m..m.",
  "ccccccC..m..m.",
  "ccccccC..m..m.",
  "CCccccC.m...m.",
  "...CccC....m..",
  "....CcC...m...",
  ".....CC.......",
  "..............",
  "..............",
];
ICONS.sound_off = [         // the same loudspeaker with a red cross
  "..............",
  ".....cc.......",
  "....ccC.......",
  "...cccC.......",
  "ccccccC.rr..rr",
  "ccccccC.rrrrrr",
  "ccccccC..rrrr.",
  "ccccccC..rrrr.",
  "CCccccC.rrrrrr",
  "...CccC.rr..rr",
  "....CcC.......",
  ".....CC.......",
  "..............",
  "..............",
];

// The radar screen is round, so it is easier to work out each pixel than to type it:
// a dark green disc in a steel rim, two range rings, a bright wedge for the sweep
// and a pink blip.
function radarIcon() {
  const b = new P.Buf(14, 14);
  for (let y = 0; y < 14; y++)
    for (let x = 0; x < 14; x++) {
      const dx = x + 0.5 - 7, dy = y + 0.5 - 7, d = Math.hypot(dx, dy);
      if (d > 7.1) continue;
      const angle = (Math.atan2(dy, dx) * 180) / Math.PI;       // 0 = right, -90 = straight up
      let colour = KEY.E;
      if (Math.abs(d - 3.4) < 0.5) colour = KEY.l;               // range ring
      if (angle > -95 && angle <= -15 && d > 0.8) colour = angle > -38 ? KEY.w : angle > -66 ? KEY.M : KEY.m;   // the sweep, brightest at its leading edge
      if (d > 6.0) colour = dx + dy < 0 ? KEY.S : KEY.d;         // steel rim, lit from the top left
      b.pset(x, y, colour);
    }
  b.rect(3, 8, 5, 10, KEY.p);                                    // the blip: the rival's truck
  b.pset(3, 8, KEY.P);
  b.rect(6, 6, 8, 8, KEY.c);                                     // the hub
  return b;
}

// Badges for the two players: a coloured plate with "P1" or "P2" in white.
function badge(base, light, dark, digit) {
  const rows = [
    ".LLLLLLLLLLLL.",
    "LLxxxxxxxxxxxD",
    "Lxxxxxxxxxxxxd",
    "Lxxxxxxxxxxxxd",
    "Lxxxxxxxxxxxxd",
    "Lxxxxxxxxxxxxd",
    "Lxxxxxxxxxxxxd",
    "Lxxxxxxxxxxxxd",
    "Lxxxxxxxxxxxxd",
    "Lxxxxxxxxxxxxd",
    "Lxxxxxxxxxxxxd",
    "Lxxxxxxxxxxxxd",
    "Lxxxxxxxxxxxdd",
    ".dddddddddddd.",
  ];
  const b = new P.Buf(14, 14);
  rows.forEach((row, y) => [...row].forEach((ch, x) => { if (ch !== ".") b.pset(x, y, ch === "L" ? light : ch === "x" ? base : dark); }));
  const LETTER_P = ["www.", "w..w", "w..w", "www.", "w...", "w...", "w..."];
  const DIGITS = { 1: [".w.", "ww.", ".w.", ".w.", ".w.", ".w.", "www"], 2: [".ww.", "w..w", "...w", "..w.", ".w..", "w...", "wwww"] };
  const stamp = (glyph, gx, gy) => {
    glyph.forEach((row, y) => [...row].forEach((ch, x) => { if (ch === "w") b.pset(gx + x + 1, gy + y + 1, INK); }));          // a dark shadow first
    glyph.forEach((row, y) => [...row].forEach((ch, x) => { if (ch === "w") b.pset(gx + x, gy + y, KEY.w); }));
  };
  const width = 4 + 1 + DIGITS[digit][0].length, left = Math.floor((14 - width) / 2);
  stamp(LETTER_P, left, 3);
  stamp(DIGITS[digit], left + 5, 3);
  return b;
}

// Single scoops for particles: 7x7 before the outline, 9x9 after.
const scoop = (swaps) => art(recolour([
  "..PPp..",
  ".PPppp.",
  "PPppppp",
  "Ppppppq",
  "ppppppq",
  ".ppppq.",
  "..qqq..",
], swaps), "scoop");

const sprites = {};                                              // name -> finished picture
for (const name of Object.keys(ICONS)) sprites[name] = P.outline(art(ICONS[name], name), INK);
sprites.icon_radar = P.outline(radarIcon(), INK);
sprites.badge_p1 = P.outline(badge(PINK, KEY.P, KEY.q, 1), INK);
sprites.badge_p2 = P.outline(badge(BLUE, KEY.B, KEY.n, 2), INK);
sprites.scoop_pink = P.outline(scoop({}), INK);
sprites.scoop_mint = P.outline(scoop({ p: "m", P: "M", q: "T" }), INK);
sprites.scoop_vanilla = P.outline(scoop({ p: "c", P: "w", q: "C" }), INK);

// ---------------------------------------------------------------- the logo
// Big letters: 8 wide (I is 4, M is 10) and 13 tall, with strokes 3 pixels thick.
const BIG = {
  I: ["XXXX", "XXXX", "XXXX", "XXXX", "XXXX", "XXXX", "XXXX", "XXXX", "XXXX", "XXXX", "XXXX", "XXXX", "XXXX"],
  C: [".XXXXXX.", "XXXXXXXX", "XXXXXXXX", "XXX..XXX", "XXX.....", "XXX.....", "XXX.....", "XXX.....", "XXX.....", "XXX..XXX", "XXXXXXXX", "XXXXXXXX", ".XXXXXX."],
  E: ["XXXXXXXX", "XXXXXXXX", "XXXXXXXX", "XXX.....", "XXX.....", "XXXXXXX.", "XXXXXXX.", "XXXXXXX.", "XXX.....", "XXX.....", "XXXXXXXX", "XXXXXXXX", "XXXXXXXX"],
  R: ["XXXXXXX.", "XXXXXXXX", "XXXXXXXX", "XXX..XXX", "XXX..XXX", "XXXXXXXX", "XXXXXXX.", "XXXXXX..", "XXX.XXX.", "XXX..XXX", "XXX..XXX", "XXX..XXX", "XXX..XXX"],
  A: ["..XXXX..", ".XXXXXX.", "XXXXXXXX", "XXX..XXX", "XXX..XXX", "XXX..XXX", "XXXXXXXX", "XXXXXXXX", "XXXXXXXX", "XXX..XXX", "XXX..XXX", "XXX..XXX", "XXX..XXX"],
  M: ["XXX....XXX", "XXXX..XXXX", "XXXXXXXXXX", "XXXXXXXXXX", "XXX.XX.XXX", "XXX.XX.XXX", "XXX....XXX", "XXX....XXX", "XXX....XXX", "XXX....XXX", "XXX....XXX", "XXX....XXX", "XXX....XXX"],
  T: ["XXXXXXXX", "XXXXXXXX", "XXXXXXXX", "..XXXX..", "..XXXX..", "..XXXX..", "..XXXX..", "..XXXX..", "..XXXX..", "..XXXX..", "..XXXX..", "..XXXX..", "..XXXX.."],
  U: ["XXX..XXX", "XXX..XXX", "XXX..XXX", "XXX..XXX", "XXX..XXX", "XXX..XXX", "XXX..XXX", "XXX..XXX", "XXX..XXX", "XXX..XXX", "XXXXXXXX", "XXXXXXXX", ".XXXXXX."],
  K: ["XXX..XXX", "XXX..XXX", "XXX.XXX.", "XXX.XXX.", "XXXXXX..", "XXXXX...", "XXXXX...", "XXXXXX..", "XXX.XXX.", "XXX.XXX.", "XXX..XXX", "XXX..XXX", "XXX..XXX"],
};
// Small letters for "DURHAM": 6 wide (M is 8) and 8 tall, strokes 2 pixels thick.
const SMALL = {
  D: ["XXXXX.", "XXXXXX", "XX..XX", "XX..XX", "XX..XX", "XX..XX", "XXXXXX", "XXXXX."],
  U: ["XX..XX", "XX..XX", "XX..XX", "XX..XX", "XX..XX", "XX..XX", "XXXXXX", ".XXXX."],
  R: ["XXXXX.", "XXXXXX", "XX..XX", "XXXXXX", "XXXXX.", "XX.XX.", "XX..XX", "XX..XX"],
  H: ["XX..XX", "XX..XX", "XX..XX", "XXXXXX", "XXXXXX", "XX..XX", "XX..XX", "XX..XX"],
  A: [".XXXX.", "XXXXXX", "XX..XX", "XX..XX", "XXXXXX", "XXXXXX", "XX..XX", "XX..XX"],
  M: ["XX....XX", "XXX..XXX", "XXXXXXXX", "XX.XX.XX", "XX.XX.XX", "XX....XX", "XX....XX", "XX....XX"],
};

// Write a word into a buffer. Returns where each letter started, so drips can hang off them.
function writeWord(b, font, word, x, y, colour, gap, wordGap) {
  const starts = [];
  for (const ch of word) {
    if (ch === " ") { x += wordGap - gap; starts.push(null); continue; }
    const glyph = font[ch];
    glyph.forEach((row, j) => [...row].forEach((c, i) => { if (c === "X") b.pset(x + i, y + j, colour); }));
    starts.push(x);
    x += glyph[0].length + gap;
  }
  return { starts, end: x - gap };
}
const wordWidth = (font, word, gap, wordGap) => writeWord(new P.Buf(1, 1), font, word, 0, 0, INK, gap, wordGap).end;

function drawLogoCone(b, x, y) {                                 // a two-scoop cone, 14 wide; (x, y) is its top-left corner
  const WAFFLE = [226, 170, 96], WAFFLE_DARK = [196, 132, 68], WAFFLE_LIGHT = [246, 204, 136];
  for (let j = 0; j < 20; j++) {                                 // the cone: a triangle with a criss-cross pattern
    const half = 6 * (1 - j / 20) + 0.6;
    for (let i = 0; i < 14; i++) {
      const dx = i + 0.5 - 7;
      if (Math.abs(dx) > half) continue;
      const cross = (i + j) % 4 === 0 || (i - j + 40) % 4 === 0;
      b.pset(x + i, y + 19 + j, cross ? WAFFLE_DARK : dx < -half + 1.2 ? WAFFLE_LIGHT : WAFFLE);
    }
  }
  const ball = (cx, cy, r, base, light, dark) => {               // a round scoop lit from the top left
    for (let j = -8; j <= 8; j++) for (let i = -8; i <= 8; i++) {
      const dx = i + 0.5, dy = j + 0.5, d = Math.hypot(dx, dy);
      if (d > r) continue;
      const lit = (-dx - dy) / r;                                // +1 facing the light, -1 facing away
      b.pset(x + cx + i, y + cy + j, lit > 0.55 ? light : lit < -0.75 ? dark : base);
    }
  };
  ball(7, 14, 6.6, KEY.m, KEY.M, KEY.T);                         // mint scoop underneath
  for (const i of [1, 2, 5, 6, 7, 10, 11, 12]) b.pset(x + i, y + 20, i > 9 ? KEY.T : KEY.m);    // its wavy lower edge
  for (const i of [1, 6, 11]) b.pset(x + i, y + 21, KEY.m);
  ball(7, 6, 5.6, KEY.p, KEY.P, KEY.q);                          // pink scoop on top
  b.rect(x + 6, y - 1, x + 8, y + 1, KEY.r); b.pset(x + 6, y - 1, KEY.h);   // a cherry
}

function makeLogo() {
  const GAP = 2, WORD_GAP = 7, TITLE = "ICE CREAM TRUCK", SUB = "DURHAM";
  const CONE_W = 14, titleX = CONE_W + 4, titleY = 2;
  const titleW = wordWidth(BIG, TITLE, GAP, WORD_GAP);
  const b = new P.Buf(titleX + titleW, 42);

  // 1. the title in flat pink, then drips of the same pink hanging off some letters
  const { starts } = writeWord(b, BIG, TITLE, titleX, titleY, KEY.p, GAP, WORD_GAP);
  const bottom = titleY + 13;                                    // the first row under the letters
  const erase = (x, y) => { b.px[y * b.w + x] = 0; };
  const pinkDrips = [[0, 0, 3, 6], [1, 4, 2, 2], [4, 2, 3, 4], [6, 5, 3, 3], [7, 0, 3, 6], [8, 7, 3, 8], [10, 2, 4, 5], [11, 0, 3, 3], [14, 5, 3, 7]];     // [letter, x inside it, width, length]
  const mintDrips = [[2, 0, 3, 5], [5, 5, 3, 7], [12, 2, 4, 5]];
  for (const [letter, dx, width, length] of pinkDrips) {
    const x = starts[letter] + dx;
    b.rect(x, bottom, x + width, bottom + length, KEY.p);
    if (width > 2) { erase(x, bottom + length - 1); erase(x + width - 1, bottom + length - 1); }
  }

  // 2. shade the pink: a light top edge and a dark bottom edge on every stroke
  const flat = b.px.slice();
  const wasPink = (x, y) => x >= 0 && y >= 0 && x < b.w && y < b.h && (flat[y * b.w + x] >>> 24) !== 0;
  for (let y = 0; y < b.h; y++) for (let x = 0; x < b.w; x++) {
    if (!wasPink(x, y)) continue;
    if (!wasPink(x, y - 1)) b.pset(x, y, KEY.P);
    else if (!wasPink(x, y + 1)) b.pset(x, y, KEY.q);
  }

  // 3. mint drips on top, each with a light left side, and a few loose drops
  for (const [letter, dx, width, length] of mintDrips) {
    const x = starts[letter] + dx, top = bottom - 1;       // start on the letter's bottom row, so no dark line cuts the drip off
    b.rect(x, top, x + width, bottom + length, KEY.m);
    b.rect(x, top, x + 1, bottom + length - 1, KEY.M);
    b.rect(x + width - 1, top, x + width, bottom + length - 1, KEY.T);
    if (width > 2) { erase(x, bottom + length - 1); erase(x + width - 1, bottom + length - 1); }
  }
  for (const [letter, dx, dy, colour] of [[8, 8, 10, KEY.p], [5, 6, 9, KEY.m], [14, 6, 9, KEY.p]]) b.pset(starts[letter] + dx, bottom + dy, colour);

  // 4. "DURHAM" in cream, centred under the title, with a darker bottom edge
  const SUB_GAP = 4, subW = wordWidth(SMALL, SUB, SUB_GAP, 0), subX = titleX + Math.floor((titleW - subW) / 2), subY = 31;
  writeWord(b, SMALL, SUB, subX, subY, KEY.c, SUB_GAP, 0);
  for (let x = subX; x < subX + subW; x++) for (let y = subY; y < subY + 8; y++)
    if (b.get(x, y) === P.col(KEY.c) && !(b.get(x, y + 1) >>> 24)) b.pset(x, y, KEY.C);
  for (const side of [-1, 1]) {                                  // a small mint dash on each side
    const x = side < 0 ? subX - 12 : subX + subW + 5;
    b.rect(x, subY + 3, x + 7, subY + 5, KEY.m);
  }

  // 5. the cone on the left, the outline round everything, and a dark shadow one pixel below
  drawLogoCone(b, 0, 2);
  const lined = P.outline(b, INK);
  const out = new P.Buf(lined.w, lined.h + 1);
  for (let y = 0; y < lined.h; y++) for (let x = 0; x < lined.w; x++) if (lined.get(x, y) >>> 24) out.pset(x, y + 1, INK);
  out.sprite(lined, 0, 0);
  return out;
}
sprites.logo = makeLogo();

// ---------------------------------------------------------------- write the game files
// Small sprites sit in a row of 18-pixel cells (one clear pixel around each); the logo goes underneath.
const ORDER = ["icon_gps", "icon_astar", "icon_almanac", "icon_window", "icon_chip", "icon_satellite", "icon_thermo",
  "icon_radar", "icon_brain", "icon_freezer", "icon_cooler", "icon_engine",
  "star_full", "star_empty", "coin", "lock", "trophy", "medal_gold", "medal_silver", "medal_bronze",
  "scoop_pink", "scoop_mint", "scoop_vanilla", "badge_p1", "badge_p2", "sound_on", "sound_off"];
for (const name of ORDER) if (!sprites[name]) throw new Error("missing sprite " + name);
const CELL = 18, COLS = 9, rowsOfIcons = Math.ceil(ORDER.length / COLS);
const sheet = new P.Buf(Math.max(COLS * CELL, sprites.logo.w + 2), rowsOfIcons * CELL + sprites.logo.h + 2);
const where = {};
ORDER.forEach((name, i) => {
  const s = sprites[name], x = (i % COLS) * CELL + 1, y = Math.floor(i / COLS) * CELL + 1;
  sheet.sprite(s, x, y);
  where[name] = [x, y, s.w, s.h];
});
sheet.sprite(sprites.logo, 1, rowsOfIcons * CELL + 1);
where.logo = [1, rowsOfIcons * CELL + 1, sprites.logo.w, sprites.logo.h];
fs.mkdirSync("assets", { recursive: true });
P.save(sheet, "assets/ui.png");
fs.writeFileSync("assets/ui.json", JSON.stringify({ sprites: where }, null, 1));

// ---------------------------------------------------------------- preview sheets (for looking at, not for the game)
const SHOTS = ".studio/shots/art";
fs.mkdirSync(SHOTS, { recursive: true });
// Each icon at 1x, 3x and 5x, on the panel purple (top strip) and the lawn green (bottom strip).
function iconStrip(names) {
  const CW = 164, CH = 100, out = new P.Buf(names.length * CW, CH * 2);
  [PANEL, LAWN].forEach((bg, k) => {
    out.rect(0, k * CH, out.w, (k + 1) * CH, bg);
    names.forEach((name, i) => {
      const s = sprites[name], x = i * CW + 6, y = k * CH + 14;
      P.text(out, x, k * CH + 4, name.replace(/_/g, " "), k ? INK : CREAM, 1);
      out.sprite(s, x, y + 64); out.sprite(s.scaled(3), x + 22, y + 32); out.sprite(s.scaled(5), x + 76, y);
    });
  });
  return out;
}
for (let i = 0, n = 1; i < ORDER.length; i += 7, n++) P.save(iconStrip(ORDER.slice(i, i + 7)), `${SHOTS}/icons_${n}.png`);

// The logo at 4x and 2x over a piece of the town darkened by half, as the title screen will show it.
const town = P.crop(P.load("assets/world.png"), 300, 150, 225, 144).scaled(4);
for (let i = 0; i < town.px.length; i++) { const [r, g, bl] = P.unpack(town.px[i]); town.px[i] = P.col([r / 2, g / 2, bl / 2]); }
const big = sprites.logo.scaled(4), half = sprites.logo.scaled(2);
town.sprite(big, Math.floor((town.w - big.w) / 2), 40);
town.sprite(half, Math.floor((town.w - half.w) / 2), 300);
town.sprite(sprites.logo, Math.floor((town.w - sprites.logo.w) / 2), 460);
P.save(town, `${SHOTS}/logo_on_town.png`);
const zoom = new P.Buf(sprites.logo.w * 6 + 24, sprites.logo.h * 6 + 24);
zoom.rect(0, 0, zoom.w, zoom.h, PANEL);
zoom.sprite(sprites.logo.scaled(6), 12, 12);
P.save(zoom, `${SHOTS}/logo_zoom.png`);
P.save(P.sheet([{ buf: sheet, label: "ASSETS/UI.PNG 4X", scale: 4 }]), `${SHOTS}/ui_sheet.png`);
console.log("saved assets/ui.png", sheet.w + "x" + sheet.h, "with", Object.keys(where).length, "sprites; logo", sprites.logo.w + "x" + sprites.logo.h);
