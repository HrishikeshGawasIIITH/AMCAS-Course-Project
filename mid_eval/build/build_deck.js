// Mid-evaluation deck. Run: node build_deck.js  (reads ../../v1 results; pending items show as placeholders)
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require("./apply_theme.js");

const V1 = path.join(__dirname, "..", "..", "v1");
const OUT = path.join(__dirname, "..", "AMCAS_MidEval_v1.pptx");

// ------------------------------------------------------------------ data
const P = JSON.parse(fs.readFileSync(path.join(V1, "fault_params.json"))).modes;
const VS = Object.keys(P).map(Number).sort((a, b) => a - b);
const pm = (v) => P[Object.keys(P).find((k) => Math.abs(Number(k) - v) < 1e-6)];
function rows(model) {
  const f = path.join(V1, "results", model + ".jsonl");
  if (!fs.existsSync(f)) return [];
  return fs.readFileSync(f, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
}
const mean = (a) => (a.length ? a.reduce((s, x) => s + x, 0) / a.length : null);
const median = (a) => { if (!a.length) return null; const b = [...a].sort((x, y) => x - y); return b[Math.floor(b.length / 2)]; };
function pick(R, f) { return R.filter(f).map((r) => r.value); }
const DB = rows("distilbert"), G2 = rows("gpt2");
const dbClean = (fmt) => mean(pick(DB, (r) => r.exp === "clean" && r.fmt === fmt));
const dbUni = (fmt, ber) => mean(pick(DB, (r) => r.exp === "uniform" && r.fmt === fmt && Math.abs(r.ber / ber - 1) < 1e-6));
const sramVal = (R, fmt, pol, V, stat) => stat(pick(R, (r) => r.exp === "sram" && r.fmt === fmt && r.policy === pol && Math.abs(r.V - V) < 1e-6));
const relE = (R, fmt, pol, V) => {
  const r = R.find((x) => x.exp === "sram" && x.fmt === fmt && x.policy === pol && Math.abs(x.V - V) < 1e-6);
  const r8 = R.find((x) => x.exp === "sram" && x.fmt === "int8");
  if (!r || !r8) return null;
  const eH = pm(1.8).E_read_bit_pJ, eL = pm(V).E_read_bit_pJ;
  return (r.total_bits * (r.frac_H * eH + (1 - r.frac_H) * eL)) / (r8.total_bits * eH);
};
const POLV = [1.1, 1.0, 0.9, 0.85, 0.8];
const haveDB4 = POLV.every((v) => sramVal(DB, "int4", "allL", v, mean) !== null);
const haveG2 = POLV.every((v) => sramVal(G2, "int8", "allL", v, median) !== null);
const pct = (x) => (x === null ? "n/a" : (100 * x).toFixed(1) + " %");
const sci = (x) => { if (!x) return "0"; const e = Math.floor(Math.log10(x)); const m = x / 10 ** e; return `${m.toFixed(1)}e${e}`; };

// ------------------------------------------------------------------ theme
const THEME = {
  name: "Pine Signal",
  headFontFace: "Century Schoolbook",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B1F1D", lt1: "FFFFFF", dk2: "12352F", lt2: "EDF1EE",
    accent1: "E2582D", accent2: "2F8F83", accent3: "D9A93A", accent4: "6B5B95",
    accent5: "8FA3A0", accent6: "34495E", hlink: "2F8F83", folHlink: "6B5B95",
  },
};
const HEX = THEME.colors;
const MONO = "Courier New";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "AMCAS mid-evaluation: precision-scalable SRAM";
pres.author = "[Team]";
const C = pres.SchemeColor;

// ------------------------------------------------------------------ layouts
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: HEX.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.05, w: 11.2, h: 1.9, fontFace: THEME.headFontFace, fontSize: 42, color: "FFFFFF", valign: "top", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.15, w: 10.5, h: 0.9, fontSize: 18, color: "BFD3CC", valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: "FFFFFF" },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.62, w: 12.1, h: 0.85, fontFace: THEME.headFontFace, fontSize: 32, color: HEX.dk2, valign: "top", align: "left", margin: 0 }, text: "" } },
    { text: { text: "AMCAS mid-eval  /  v1", options: { x: 0.6, y: 7.02, w: 4, h: 0.3, fontFace: MONO, fontSize: 10, color: HEX.accent5, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.6, h: 0.3, fontFace: MONO, fontSize: 10, color: HEX.accent5, align: "right" },
});
pres.defineSlideMaster({
  title: "DARK",
  background: { color: HEX.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.62, w: 12.1, h: 0.85, fontFace: THEME.headFontFace, fontSize: 32, color: "FFFFFF", valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.6, h: 0.3, fontFace: MONO, fontSize: 10, color: "8FB5AA", align: "right" },
});

// ------------------------------------------------------------------ helpers
function kicker(s, n, label, dark) {
  s.addText(`${String(n).padStart(2, "0")}   ${label.toUpperCase()}`, { x: 0.6, y: 0.28, w: 8, h: 0.3, fontFace: MONO, fontSize: 11, bold: true, color: dark ? C.accent3 : C.accent1, margin: 0, isTextBox: true, objectName: "kicker" });
}
function card(s, x, y, w, h, fill, name) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill || C.background2 }, line: { type: "none" }, objectName: name || "card" });
}
function chip(s, x, y, text, color, w) {
  s.addText(text, { shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.06, x, y, w: w || 1.5, h: 0.32, fill: { color }, color: "FFFFFF", fontFace: MONO, fontSize: 10, bold: true, align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: "chip" });
}
function pending(s, x, y, w, h, text) {
  s.addText(text, { shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.06, x, y, w, h, fill: { color: "FAFBFA" }, line: { color: HEX.accent5, width: 1.25, dashType: "dash" }, color: C.accent6, fontFace: MONO, fontSize: 13, align: "center", valign: "middle", margin: 0.15, isTextBox: true, objectName: "pending placeholder" });
}
function txt(s, text, o) { s.addText(text, Object.assign({ isTextBox: true, margin: 0, color: C.text1, fontSize: 16, valign: "top" }, o)); }
function bullets(s, items, o) {
  s.addText(items.map((t, i) => ({ text: t, options: { bullet: { indent: 16 }, breakLine: i < items.length - 1 } })),
    Object.assign({ isTextBox: true, margin: 0, color: C.text1, fontSize: 17, paraSpaceAfter: 9, valign: "top" }, o));
}
function arrow(s, x1, y1, x2, y2, color) {
  s.addShape(pres.shapes.LINE, { x: x1, y: y1, w: x2 - x1, h: y2 - y1, line: { color: color || HEX.accent5, width: 1.75, endArrowType: "triangle" }, objectName: "arrow" });
}
const chartBase = () => ({
  catAxisLabelColor: "4A5A55", valAxisLabelColor: "4A5A55", catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
  catAxisLabelFontSize: 11, valAxisLabelFontSize: 11, valGridLine: { color: "DDE4E0", size: 0.75 }, catGridLine: { style: "none" },
  legendFontFace: "+mn-lt", legendFontSize: 11, legendColor: "4A5A55", titleFontFace: "+mn-lt", titleColor: "1B1F1D", titleFontSize: 13,
  catAxisTitleFontFace: "+mn-lt", valAxisTitleFontFace: "+mn-lt", catAxisTitleColor: "4A5A55", valAxisTitleColor: "4A5A55", catAxisTitleFontSize: 11, valAxisTitleFontSize: 11,
});

let n = 0;
const sec = (t) => pres.addSection({ title: t });

// ================================================================== 1 title
sec("Opening");
{
  const s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Opening" }); n++;
  s.addText("ECE2.414 ADVANCED MEMORY CIRCUITS AND SYSTEMS", { x: 0.8, y: 1.35, w: 9, h: 0.35, fontFace: MONO, fontSize: 12, bold: true, color: C.accent3, margin: 0, isTextBox: true });
  s.addText("Precision-scalable SRAM for quantized transformer inference", { placeholder: "title" });
  s.addText("Mid-evaluation: work done in version 1 and open items", { placeholder: "body" });
  s.addText([{ text: "[Team member names]", options: { breakLine: true } }, { text: "[Roll numbers]  |  [Date of review]" }],
    { x: 0.8, y: 5.55, w: 7, h: 0.8, fontSize: 16, color: "FFFFFF", margin: 0, isTextBox: true, objectName: "team placeholder" });
  s.addText("sky130  /  OpenRAM  /  ngspice  /  PyTorch", { x: 8.3, y: 6.55, w: 4.4, h: 0.35, fontFace: MONO, fontSize: 11, color: "8FB5AA", align: "right", margin: 0, isTextBox: true });
  s.addNotes("Good morning. We present the mid-evaluation of our AMCAS project. The project studies approximate SRAM for quantized transformer inference. We use one 8T SRAM array with two operating modes. A compiler flag selects the mode for each block of data. This talk shows the work in version 1 and the open items.");
}

// ================================================================== 2 problem
sec("Problem and plan");
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Problem and plan" }); n++;
  kicker(s, n, "The problem");
  s.addText("Low SRAM voltage saves energy and adds bit errors", { placeholder: "title" });
  bullets(s, ["SRAM supply sets most of the memory energy", "A lower supply causes read and write failures", "INT8 and INT4 weights tolerate more bit errors than FP16"], { x: 0.6, y: 1.9, w: 5.6, h: 2.2 });
  txt(s, [{ text: "Our goal: ", options: { bold: true, color: C.accent1 } }, { text: "one 8T array, two modes. A compiler flag picks the mode for each tensor." }],
    { x: 0.6, y: 4.55, w: 5.6, h: 1.2, fontSize: 18, fontFace: THEME.headFontFace, italic: true });
  // mode cards
  card(s, 6.9, 1.9, 2.75, 3.9, C.accent6, "mode H card");
  card(s, 9.95, 1.9, 2.75, 3.9, C.background2, "mode L card");
  txt(s, "MODE H", { x: 7.15, y: 2.15, w: 2.3, h: 0.35, fontFace: MONO, fontSize: 13, bold: true, color: C.accent3 });
  txt(s, "1.8 V", { x: 7.15, y: 2.6, w: 2.3, h: 0.9, fontFace: THEME.headFontFace, fontSize: 44, color: C.background1 });
  txt(s, "Full speed\nNear-zero errors\nFor critical data", { x: 7.15, y: 3.75, w: 2.3, h: 1.6, fontSize: 16, color: C.background1, paraSpaceAfter: 6 });
  txt(s, "MODE L", { x: 10.2, y: 2.15, w: 2.3, h: 0.35, fontFace: MONO, fontSize: 13, bold: true, color: C.accent1 });
  txt(s, "0.85 to 1.0 V", { x: 10.2, y: 2.6, w: 2.4, h: 0.9, fontFace: THEME.headFontFace, fontSize: 28, color: C.text2, valign: "middle" });
  txt(s, "Slower timing\nSome bit errors\nFor tolerant data", { x: 10.2, y: 3.75, w: 2.3, h: 1.6, fontSize: 16, color: C.text1, paraSpaceAfter: 6 });
  s.addNotes("SRAM supply voltage controls most of the memory energy. A lower voltage saves energy. It also causes bit errors. Quantized INT8 and INT4 weights tolerate more bit errors than FP16 weights. We want to use this tolerance. Mode H keeps the full supply and gives almost zero errors. Mode L lowers the array supply and runs slower. Mode L saves energy and adds some errors. A compiler flag sends critical data to Mode H.");
}

// ================================================================== 3 deliverables
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Problem and plan" }); n++;
  kicker(s, n, "Status at mid-eval");
  s.addText("Three deliverables and where each one stands", { placeholder: "title" });
  const D = [
    ["Bitcell variant", "sky130 OpenRAM dp_cell (8T, 1RW + 1R). Characterized with Monte Carlo at 10 supply values.", "V1 DONE", C.accent2],
    ["Fault-injection framework", "GPU injector for FP16, INT8 and INT4 weights. Uses the SPICE-based fault model.", "V1 DONE", C.accent2],
    ["Accuracy vs energy curve", haveG2 ? "DistilBERT and GPT-2 curves complete." : "DistilBERT INT8 curve complete. GPT20112 and INT4 runs in progress.", haveG2 ? "V1 DONE" : "PARTIAL", haveG2 ? C.accent2 : C.accent3],
  ];
  D.forEach(([h, b, st, col], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.95, 3.8, 3.4, C.background2, "deliverable card");
    txt(s, String(i + 1), { x: x + 0.3, y: 2.15, w: 1, h: 0.9, fontFace: THEME.headFontFace, fontSize: 48, color: C.accent1 });
    chip(s, x + 2.0, 2.35, st, col, 1.5);
    txt(s, h, { x: x + 0.3, y: 3.2, w: 3.2, h: 0.5, fontSize: 19, bold: true, color: C.text2 });
    txt(s, b, { x: x + 0.3, y: 3.8, w: 3.2, h: 1.8, fontSize: 15, color: C.text1 });
  });
  txt(s, "Version 2 (final) refines each item. See the last slide.", { x: 0.6, y: 5.75, w: 9, h: 0.4, fontSize: 14, italic: true, color: C.accent6 });
  s.addNotes("The project has three deliverables. The first is the bitcell variant. We use the 8T dual-port cell from the sky130 OpenRAM library. We characterized it with Monte Carlo simulation. The second is the fault-injection framework. Version 1 works for FP16, INT8 and INT4 weights. The third is the accuracy-versus-energy curve. The DistilBERT curve is complete. The GPT-2 runs continue now.");
}

// ================================================================== 4 literature
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Problem and plan" }); n++;
  kicker(s, n, "From the literature");
  s.addText("We join three published methods into one flow", { placeholder: "title" });
  const L = [
    ["Cell failure probability", "Mukhopadhyay et al., TCAD 2005\nChen et al., TVLSI 2009", "P(fail) per cell vs VDD"],
    ["Fault map", "Chandramoorthy et al., HPCA 2019", "Nested maps, per-cell weakness"],
    ["Injection on integer codes", "Stutz et al., TPAMI 2022\nGao et al., ISCAS 2024", "Flip stored INT codes, measure accuracy"],
  ];
  L.forEach(([h, src, out], i) => {
    const x = 0.6 + i * 4.2;
    s.addShape(pres.shapes.OVAL, { x: x, y: 2.0, w: 0.6, h: 0.6, fill: { color: C.accent2 }, line: { type: "none" }, objectName: "step dot" });
    txt(s, String(i + 1), { x: x, y: 2.0, w: 0.6, h: 0.6, fontFace: MONO, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle" });
    txt(s, h, { x: x, y: 2.85, w: 3.6, h: 0.5, fontSize: 19, bold: true, color: C.text2 });
    txt(s, src, { x: x, y: 3.4, w: 3.6, h: 0.8, fontSize: 14, italic: true, color: C.accent6 });
    txt(s, out, { x: x, y: 4.3, w: 3.6, h: 0.6, fontSize: 15, color: C.text1 });
    if (i < 2) arrow(s, x + 0.75, 2.3, x + 4.05, 2.3);
  });
  card(s, 0.6, 5.35, 12.1, 1.0, C.background2, "gap note");
  txt(s, [{ text: "Gap: ", options: { bold: true, color: C.accent1 } }, { text: "no paper in our set of 58 joins an SRAM fault map, INT4/INT8 transformers and an energy curve." }],
    { x: 0.9, y: 5.55, w: 11.5, h: 0.6, fontSize: 17, valign: "middle" });
  s.addNotes("We collected 58 papers. We use the methods of five of them. Mukhopadhyay and Chen give the failure probability of one cell. Chandramoorthy turns that probability into a fault map. In that map, a faulty cell stays faulty at lower voltage. Stutz and Gao inject errors into the stored integer codes. No paper in our set joins these steps with an energy curve. Our framework joins them.");
}

// ================================================================== 5 macro
sec("Circuit model");
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Circuit model" }); n++;
  kicker(s, n, "Memory under test");
  s.addText("sky130 OpenRAM macro, 1 KB, 1RW + 1R ports", { placeholder: "title" });
  // block diagram
  const X = 0.6, Y = 1.95;
  card(s, X, Y, 1.55, 3.2, C.accent6, "row decoder");
  txt(s, "Row decoder\n+ WL drivers", { x: X + 0.1, y: Y + 1.0, w: 1.35, h: 1.2, fontSize: 13, color: C.background1, align: "center", valign: "middle" });
  card(s, X + 1.75, Y, 4.3, 3.2, C.background2, "cell array");
  for (let r = 0; r < 6; r++) for (let c = 0; c < 10; c++)
    s.addShape(pres.shapes.RECTANGLE, { x: X + 2.0 + c * 0.39, y: Y + 0.3 + r * 0.42, w: 0.3, h: 0.3, fill: { color: (r * 10 + c) % 23 === 7 ? HEX.accent1 : "C9D5CF" }, line: { type: "none" }, objectName: "cell" });
  txt(s, "128 x 64 dp_cell array", { x: X + 1.75, y: Y + 2.85, w: 4.3, h: 0.3, fontFace: MONO, fontSize: 11, color: C.text2, align: "center" });
  card(s, X + 1.75, Y + 3.4, 4.3, 1.1, C.accent2, "column periphery");
  txt(s, "Precharge  |  2:1 column mux  |  32 sense amps  |  write drivers", { x: X + 1.9, y: Y + 3.5, w: 4.0, h: 0.9, fontSize: 13, color: C.background1, align: "center", valign: "middle" });
  // stats
  const st = [["256 x 32 bit", "words x width"], ["4 / 8", "INT8 / INT4 weights per word"], ["9.6 pJ", "read energy per word at 1.8 V (OpenRAM .lib)"]];
  st.forEach(([a, b], i) => {
    txt(s, a, { x: 7.3, y: 1.95 + i * 1.05, w: 5.4, h: 0.6, fontFace: THEME.headFontFace, fontSize: 28, color: C.accent1 });
    txt(s, b, { x: 7.3, y: 2.55 + i * 1.05, w: 5.4, h: 0.35, fontSize: 14, color: C.accent6 });
  });
  card(s, 7.3, 5.25, 5.4, 1.2, "FBEDE7", "caveat");
  txt(s, "Limit: both ports touch the storage nodes. A read disturbs the cell like a 6T read.", { x: 7.5, y: 5.35, w: 5.0, h: 1.0, fontSize: 15, color: C.text1, valign: "middle" });
  s.addNotes("We use the macro sky130_sram_1kbyte_1rw1r_32x256_8 from OpenRAM. It stores 256 words of 32 bits. One word holds four INT8 weights or eight INT4 weights. The array has 128 rows and 64 columns. The macro includes decoders, precharge, sense amplifiers and write drivers. The cell is a dual-port 8T cell. Both ports connect to the storage nodes. Thus a read disturbs the cell like a 6T read. We state this limit in the report.");
}

// ================================================================== 6 simulation
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Circuit model" }); n++;
  kicker(s, n, "Simulation setup");
  s.addText("Fast Monte Carlo with flattened model cards", { placeholder: "title" });
  const F = ["Schematic\nnetlist", "Flattened\nmodel cards", "dVth per\ntransistor", "250 columns\nper netlist", "ngspice\n16 jobs"];
  F.forEach((t, i) => {
    const x = 0.6 + i * 2.5;
    card(s, x, 1.95, 2.05, 1.3, i === 2 ? C.accent1 : C.background2, "flow step");
    txt(s, t, { x: x + 0.1, y: 1.95, w: 1.85, h: 1.3, fontSize: 15, bold: true, color: i === 2 ? C.background1 : C.text2, align: "center", valign: "middle" });
    if (i < 4) arrow(s, x + 2.1, 2.6, x + 2.45, 2.6);
  });
  const st = [["5.6 GB to 0.3 GB", "ngspice memory after flattening"], ["29.8 / 38.4 mV", "sigma Vth, NMOS / PMOS (PDK slopes)"], ["1000 cells", "per VDD, 10 VDD values, TT, 27 C"]];
  st.forEach(([a, b], i) => {
    const x = 0.6 + i * 4.1;
    txt(s, a, { x, y: 3.9, w: 3.9, h: 0.7, fontFace: THEME.headFontFace, fontSize: 28, color: C.accent2 });
    txt(s, b, { x, y: 4.6, w: 3.9, h: 0.6, fontSize: 14, color: C.accent6 });
  });
  txt(s, "Flattening removes per-device mismatch. We add it back as an instance threshold shift (delvto).", { x: 0.6, y: 5.75, w: 12, h: 0.5, fontSize: 15, italic: true, color: C.text1 });
  s.addNotes("A full macro transient did not converge in ngspice. Thus we simulate columns. Each netlist holds 250 independent columns with one test cell each. We use the schematic netlist and flattened model cards. Flattening cut memory from 5.6 GB to 0.3 GB. Flattening also removes per-device mismatch. We add mismatch back as a threshold shift on every transistor. The PDK mismatch slopes give a sigma of 29.8 mV for NMOS and 38.4 mV for PMOS. We simulate 1000 cells at each of ten supply values.");
}

// ================================================================== 7 failure checks
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Circuit model" }); n++;
  kicker(s, n, "What we measure");
  s.addText("Four failure checks for every simulated cell", { placeholder: "title" });
  const Q = [
    ["Write failure", "The cell does not flip within the write pulse (3x nominal write time)."],
    ["Sense failure", "Bitline difference at sense time is smaller than the sense amp offset (sigma 18 mV)."],
    ["Read disturb", "The stored value flips during a read on port 1."],
    ["Hold failure", "The cell loses data while idle at the mode supply."],
  ];
  Q.forEach(([h, b], i) => {
    const x = 0.6 + (i % 2) * 6.15, y = 1.95 + Math.floor(i / 2) * 2.1;
    card(s, x, y, 5.95, 1.85, C.background2, "check card");
    txt(s, h, { x: x + 0.3, y: y + 0.25, w: 5.3, h: 0.45, fontSize: 19, bold: true, color: C.text2 });
    txt(s, b, { x: x + 0.3, y: y + 0.8, w: 5.3, h: 0.9, fontSize: 15 });
  });
  txt(s, "Each failure gives a stuck-at bit. The stuck value depends on the stored data.", { x: 0.6, y: 6.25, w: 12, h: 0.4, fontSize: 15, italic: true, color: C.accent6 });
  s.addNotes("We check four failure types for each cell. A write failure means the cell does not flip within the write pulse. A sense failure means the bitline difference is smaller than the sense amplifier offset. A read disturb means the stored value flips during a read. A hold failure means the cell loses data while idle. Each failure gives a stuck-at bit. The stuck value depends on the stored data.");
}

// ================================================================== 8 BER chart
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Circuit model" }); n++;
  kicker(s, n, "Fault model result");
  s.addText("Bit error rate rises fast below 1.0 V", { placeholder: "title" });
  const cl = (x) => Math.max(x, 1e-12);
  const labels = VS.map((v) => v.toFixed(2));
  s.addChart(pres.charts.LINE, [
    { name: "Effective BER", labels, values: VS.map((v) => cl(pm(v).BER_eff)) },
    { name: "Write failure", labels, values: VS.map((v) => cl(0.5 * (pm(v).pw1 + pm(v).pw0))) },
    { name: "Sense failure", labels, values: VS.map((v) => cl(0.5 * (pm(v).p_sense1 + pm(v).p_sense0))) },
  ], Object.assign(chartBase(), {
    x: 0.6, y: 1.75, w: 8.2, h: 4.95, valAxisLogScaleBase: 10, valAxisMinVal: 1e-12, valAxisMaxVal: 1, valAxisLabelFormatCode: "0E+0",
    chartColors: [HEX.dk2, HEX.accent1, HEX.accent3], lineSize: 2.25, lineDataSymbol: "circle", lineDataSymbolSize: 7,
    showLegend: true, legendPos: "b", showCatAxisTitle: true, catAxisTitle: "Array VDD (V)", showValAxisTitle: true, valAxisTitle: "Probability per bit",
    objectName: "BER vs VDD chart",
  }));
  const cs = [[1.0, "at 1.0 V"], [0.9, "at 0.9 V"], [0.85, "at 0.85 V"]];
  cs.forEach(([v, l], i) => {
    txt(s, sci(pm(v).BER_eff), { x: 9.3, y: 1.9 + i * 1.25, w: 3.4, h: 0.65, fontFace: THEME.headFontFace, fontSize: 32, color: i === 0 ? C.accent2 : C.accent1 });
    txt(s, "effective BER " + l, { x: 9.3, y: 2.55 + i * 1.25, w: 3.4, h: 0.35, fontSize: 14, color: C.accent6 });
  });
  txt(s, "Write failure dominates at low VDD. Read disturb stays near zero. Values below 1e-12 sit on the floor.", { x: 9.3, y: 5.55, w: 3.4, h: 1.1, fontSize: 13, italic: true });
  s.addNotes("This chart shows the effective bit error rate against the array supply. Errors stay at or below one in a billion down to 1.2 V. At 1.0 V the rate is 3.5 in ten million. At 0.9 V the rate rises to almost one in a thousand. Write failure is the main cause at low voltage. Read disturb stays near zero for this cell. We fit Gaussian tails to extend the 1000-sample data.");
}

// ================================================================== 9 energy
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Circuit model" }); n++;
  kicker(s, n, "Energy and speed");
  s.addText("Mode L reads cost less energy and take more time", { placeholder: "title" });
  const labels = VS.map((v) => v.toFixed(2));
  s.addChart(pres.charts.BAR, [{ name: "Read energy per 32-bit word (pJ)", labels, values: VS.map((v) => Number(pm(v).E_read_word_pJ.toFixed(2))) }],
    Object.assign(chartBase(), {
      x: 0.6, y: 1.75, w: 7.6, h: 4.9, barDir: "col", chartColors: [HEX.accent2], showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 10, dataLabelColor: "4A5A55", dataLabelFontFace: "+mn-lt", dataLabelFormatCode: "0.0",
      showLegend: false, showTitle: true, title: "Read energy per 32-bit word (pJ)", showCatAxisTitle: true, catAxisTitle: "Array VDD (V)", valAxisMinVal: 0, barGapWidthPct: 45,
      objectName: "energy chart",
    }));
  const e10 = pm(1.0).E_read_word_pJ / pm(1.8).E_read_word_pJ;
  txt(s, Math.round(100 * e10) + " %", { x: 8.8, y: 1.9, w: 3.9, h: 0.9, fontFace: THEME.headFontFace, fontSize: 48, color: C.accent1 });
  txt(s, "of the 1.8 V read energy at 1.0 V", { x: 8.8, y: 2.8, w: 3.9, h: 0.4, fontSize: 14, color: C.accent6 });
  txt(s, `${pm(1.8).t_sense_ns.toFixed(1)} to ${pm(1.0).t_sense_ns.toFixed(1)} ns`, { x: 8.8, y: 3.65, w: 3.9, h: 0.8, fontFace: THEME.headFontFace, fontSize: 36, color: C.accent2 });
  txt(s, "sense time, 1.8 V to 1.0 V", { x: 8.8, y: 4.45, w: 3.9, h: 0.4, fontSize: 14, color: C.accent6 });
  txt(s, "Energy model: bitline charge x 64 columns + periphery from the OpenRAM .lib, scaled by VDD squared.", { x: 8.8, y: 5.35, w: 3.9, h: 1.2, fontSize: 13, italic: true });
  s.addNotes("This chart shows the read energy for one 32-bit word. At 1.8 V one read uses about 9.6 pJ. At 1.0 V one read uses 3.6 pJ. That is 38 percent of the full-supply energy. The low supply also slows the cell. Sense time grows from 0.2 ns at 1.8 V to 1.4 ns at 1.0 V. Thus Mode L is the low-power and low-speed mode.");
}

// ================================================================== 10 mapping
sec("Framework and results");
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Framework and results" }); n++;
  kicker(s, n, "Fault-injection framework");
  s.addText("From the fault model to transformer weights", { placeholder: "title" });
  const F = [["Quantize", "INT8 per row\nINT4 group 128"], ["Pack", "32-bit words\nmacro order"], ["Locate", "row, column,\nsense amp"], ["Sample", "stuck-at masks\non GPU"], ["Run", "dequantize,\nevaluate"]];
  F.forEach(([h, b], i) => {
    const x = 0.6 + i * 2.5;
    s.addShape(pres.shapes.OVAL, { x: x + 0.62, y: 1.95, w: 0.8, h: 0.8, fill: { color: i === 3 ? HEX.accent1 : HEX.dk2 }, line: { type: "none" }, objectName: "step dot" });
    txt(s, String(i + 1), { x: x + 0.62, y: 1.95, w: 0.8, h: 0.8, fontFace: MONO, fontSize: 18, bold: true, color: C.background1, align: "center", valign: "middle" });
    txt(s, h, { x, y: 2.95, w: 2.05, h: 0.45, fontSize: 18, bold: true, color: C.text2, align: "center" });
    txt(s, b, { x, y: 3.45, w: 2.05, h: 0.8, fontSize: 14, color: C.accent6, align: "center" });
    if (i < 4) arrow(s, x + 1.55, 2.35, x + 3.05, 2.35);
  });
  card(s, 0.6, 4.75, 5.9, 1.25, C.background2, "note 1");
  txt(s, [{ text: "Column faults. ", options: { bold: true, color: C.accent1 } }, { text: "One sense amp offset applies to all cells of its column." }], { x: 0.85, y: 4.95, w: 5.4, h: 0.9, fontSize: 15 });
  card(s, 6.8, 4.75, 5.9, 1.25, C.background2, "note 2");
  txt(s, [{ text: "Nested maps. ", options: { bold: true, color: C.accent1 } }, { text: "The same random draws apply at every VDD. A faulty cell stays faulty at lower VDD." }], { x: 7.05, y: 4.95, w: 5.4, h: 0.9, fontSize: 15 });
  s.addNotes("This slide shows how faults reach the model. We quantize each weight matrix to INT8 or INT4 codes. We pack the codes into 32-bit words in macro order. Each bit then has a row, a column and a sense amplifier. The sampler gives each bit a stuck-at value or no fault. One sense amplifier offset applies to a full column. This gives column faults, as measured chips show. The same random draws apply at every voltage. Thus a faulty cell stays faulty at lower voltage.");
}

// ================================================================== 11 uniform check
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Framework and results" }); n++;
  kicker(s, n, "Check against literature");
  s.addText("DistilBERT with random bit flips", { placeholder: "title" });
  const bers = [1e-6, 1e-5, 1e-4, 1e-3];
  const labels = ["1e-6", "1e-5", "1e-4", "1e-3"];
  const ser = ["fp16", "int8", "int4"].map((f) => ({ name: f.toUpperCase(), labels, values: bers.map((b) => { const v = dbUni(f, b); return v === null ? 0 : Number((100 * v).toFixed(1)); }) }));
  s.addChart(pres.charts.LINE, ser, Object.assign(chartBase(), {
    x: 0.6, y: 1.75, w: 7.6, h: 4.9, chartColors: [HEX.accent1, HEX.dk2, HEX.accent3], lineSize: 2.25, lineDataSymbol: "circle", lineDataSymbolSize: 7,
    valAxisMinVal: 0, valAxisMaxVal: 100, showLegend: true, legendPos: "b", showCatAxisTitle: true, catAxisTitle: "Bit error rate (uniform, per bit)", showValAxisTitle: true, valAxisTitle: "Accuracy (%)",
    showTitle: true, title: "Emotion classification, 6 classes, 1000 test samples", objectName: "uniform BER chart",
  }));
  bullets(s, [`Clean accuracy: FP16 ${pct(dbClean("fp16"))}, INT8 ${pct(dbClean("int8"))}`, "FP16 fails at 1e-7: exponent flips make huge weights", `INT8 holds to 1e-3, falls to ${pct(dbUni("int8", 1e-2))} at 1e-2`],
    { x: 8.7, y: 1.95, w: 4.0, h: 3.0, fontSize: 15 });
  card(s, 8.7, 5.0, 4.0, 1.55, "FBF3DF", "open question");
  txt(s, "Gao et al. report INT8 holds to 1e-2. [CHECK: they may count errors per weight. That is 8x fewer per bit.]", { x: 8.9, y: 5.1, w: 3.6, h: 1.35, fontSize: 13, valign: "middle" });
  s.addNotes("First we check the framework against published results. We flip random bits at a fixed rate in DistilBERT. The task is six-class emotion classification. FP16 weights fail at a rate of one in ten million. A flip in the exponent makes a very large weight. INT8 weights keep full accuracy up to one in a thousand. INT4 weights behave like INT8 weights in this range. Gao and others report that INT8 holds up to one in a hundred. We think that they count one error per weight. That count gives a per-bit rate eight times lower. We will check this in version 2.");
}

// ================================================================== 12 accuracy vs energy (DistilBERT)
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Framework and results" }); n++;
  kicker(s, n, "Accuracy vs energy");
  s.addText("DistilBERT INT8 keeps accuracy down to 0.9 V", { placeholder: "title" });
  const labels = POLV.map((v) => v.toFixed(2));
  const POL = [["allL", "All bits in Mode L"], ["msb1H", "MSB in Mode H"], ["msbH", "Upper 4 bits in Mode H"], ["embH", "Embeddings in Mode H"]];
  s.addChart(pres.charts.LINE, POL.map(([k, nm]) => ({ name: nm, labels, values: POLV.map((v) => { const x = sramVal(DB, "int8", k, v, mean); return x === null ? 0 : Number((100 * x).toFixed(1)); }) })),
    Object.assign(chartBase(), {
      x: 0.6, y: 1.75, w: 7.6, h: 4.9, chartColors: [HEX.dk2, HEX.accent1, HEX.accent3, HEX.accent4], lineSize: 2.25, lineDataSymbol: "circle", lineDataSymbolSize: 7,
      valAxisMinVal: 0, valAxisMaxVal: 100, showLegend: true, legendPos: "b", showCatAxisTitle: true, catAxisTitle: "Mode L array VDD (V)", showValAxisTitle: true, valAxisTitle: "Accuracy (%)",
      objectName: "policy chart",
    }));
  const A = [[sramVal(DB, "int8", "allL", 1.0, mean), relE(DB, "int8", "allL", 1.0), "all bits in Mode L at 1.0 V"],
             [sramVal(DB, "int8", "msb1H", 0.85, mean), relE(DB, "int8", "msb1H", 0.85), "MSB in Mode H, rest at 0.85 V"]];
  A.forEach(([acc, e, l], i) => {
    const y = 1.95 + i * 2.05;
    card(s, 8.7, y, 4.0, 1.8, i ? "FBEDE7" : C.background2, "callout");
    txt(s, pct(acc), { x: 8.95, y: y + 0.15, w: 3.6, h: 0.75, fontFace: THEME.headFontFace, fontSize: 34, color: i ? C.accent1 : C.accent2 });
    txt(s, `at ${e === null ? "n/a" : e.toFixed(2)}x read energy`, { x: 8.95, y: y + 0.9, w: 3.6, h: 0.35, fontSize: 15, bold: true, color: C.text2 });
    txt(s, l, { x: 8.95, y: y + 1.25, w: 3.6, h: 0.35, fontSize: 13, color: C.accent6 });
  });
  txt(s, `Clean INT8 accuracy: ${pct(dbClean("int8"))}. Energy is relative to INT8 at 1.8 V.`, { x: 8.7, y: 6.15, w: 4.0, h: 0.5, fontSize: 12, italic: true });
  s.addNotes("Now we use our SRAM fault model in place of random flips. The chart shows accuracy against the Mode L supply for four policies. With all bits in Mode L, accuracy holds down to 0.9 V. At 1.0 V the model keeps 92.3 percent accuracy. It uses 38 percent of the full read energy. At 0.85 V the all-L accuracy falls to 53 percent. We can keep only the top bit in Mode H. Then accuracy stays at 92.4 percent at 0.85 V. That policy also uses 38 percent of the energy. The bit-plane split moves the safe point to a lower voltage.");
}

// ================================================================== 13 GPT-2 / INT4
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Framework and results" }); n++;
  kicker(s, n, "In progress");
  s.addText("GPT-2 and INT4 results", { placeholder: "title" });
  if (haveG2) {
    const labels = POLV.map((v) => v.toFixed(2));
    s.addChart(pres.charts.LINE, [["allL", "All bits in Mode L"], ["msb1H", "MSB in Mode H"]].map(([k, nm]) => ({ name: nm, labels, values: POLV.map((v) => Math.min(1000, Number(sramVal(G2, "int8", k, v, median).toFixed(1)))) })),
      Object.assign(chartBase(), { x: 0.6, y: 1.75, w: 6.0, h: 4.4, chartColors: [HEX.dk2, HEX.accent1], lineSize: 2.25, lineDataSymbol: "circle", showLegend: true, legendPos: "b",
        showTitle: true, title: "GPT-2 INT8, WikiText-2 perplexity (capped at 1000)", showCatAxisTitle: true, catAxisTitle: "Mode L array VDD (V)", objectName: "gpt2 chart" }));
  } else {
    pending(s, 0.6, 1.85, 6.0, 4.3, "[PENDING]\nGPT-2 INT8 / INT4\nWikiText-2 perplexity vs VDD\nfor all four policies\n\nRun in progress on RTX 3060");
  }
  if (haveDB4) {
    txt(s, "DistilBERT INT4, all bits in Mode L", { x: 6.95, y: 1.85, w: 5.75, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
    txt(s, POLV.map((v) => `${v.toFixed(2)} V:  ${pct(sramVal(DB, "int4", "allL", v, mean))}`).join("\n"), { x: 6.95, y: 2.3, w: 5.75, h: 1.7, fontFace: MONO, fontSize: 14 });
  } else {
    pending(s, 6.95, 1.85, 5.75, 2.1, "[PENDING]\nDistilBERT INT4 accuracy vs VDD");
  }
  card(s, 6.95, 4.25, 5.75, 1.9, C.background2, "finding");
  txt(s, [{ text: "Finding: ", options: { bold: true, color: C.accent1 } }, { text: "INT4 embeddings raise GPT-2 perplexity from 33 to 1314. GPT-2 shares one matrix for input embedding and output layer. We keep embeddings at INT8." }],
    { x: 7.2, y: 4.4, w: 5.3, h: 1.6, fontSize: 15, valign: "middle" });
  s.addNotes("The GPT-2 runs continue now. We will add the perplexity curve to this slide. One result is already clear. INT4 embeddings raise GPT-2 perplexity from 33 to 1314. GPT-2 uses the same matrix for the input embedding and the output layer. Thus we keep embeddings at INT8 in the INT4 format. The INT4 DistilBERT curve also runs now.");
}

// ================================================================== 14 limits
sec("Next steps");
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Next steps" }); n++;
  kicker(s, n, "Limits of version 1");
  s.addText("What version 1 does not cover yet", { placeholder: "title" });
  const L = [
    ["Corners", "TT corner at 27 C only"],
    ["Tails", "Gaussian fits, no importance sampling"],
    ["Sense amp", "Offset estimated (18 mV), not simulated"],
    ["Write test", "Reads the slow node. Overstates failures when writing a 1"],
    ["Energy", "Bitline charge + OpenRAM .lib estimate"],
    ["Scope", "Weights only; scales and LayerNorm error-free"],
  ];
  L.forEach(([h, b], i) => {
    const x = 0.6 + (i % 3) * 4.1, y = 2.0 + Math.floor(i / 3) * 1.95;
    card(s, x, y, 3.85, 1.6, C.background2, "limit card");
    txt(s, h.toUpperCase(), { x: x + 0.28, y: y + 0.25, w: 3.3, h: 0.35, fontFace: MONO, fontSize: 13, bold: true, color: C.accent1 });
    txt(s, b, { x: x + 0.28, y: y + 0.75, w: 3.3, h: 0.9, fontSize: 16 });
  });
  s.addNotes("Version 1 has clear limits. We simulate only the typical corner at 27 degrees. We extend the tails with Gaussian fits. Importance sampling comes in version 2. We estimate the sense amplifier offset as 18 mV from device sizes. We do not simulate the sense amplifier yet. The write test reads the slow node. Thus it overstates write failures for stored ones. The energy model uses bitline charge and the OpenRAM liberty file. We keep scales and LayerNorm data free of errors.");
}

// ================================================================== 15 plan
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "Next steps" }); n++;
  kicker(s, n, "Plan for the final version", true);
  s.addText("Version 2 tasks", { placeholder: "title" });
  const T = [
    ["Importance sampling and a simulated sense amp", "[Target date]"],
    ["SS and FF corners, 85 C", "[Target date]"],
    ["Per-tensor criticality flag from sensitivity data", "[Target date]"],
    ["Llama-3.2-1B and Qwen models in INT4", "[Target date]"],
    ["Energy cross-check with CACTI and NVSim", "[Target date]"],
    ["Faults in the KV cache", "[Target date]"],
  ];
  T.forEach(([t, d], i) => {
    const y = 1.85 + i * 0.68;
    txt(s, String(i + 1).padStart(2, "0"), { x: 0.6, y, w: 0.6, h: 0.5, fontFace: MONO, fontSize: 16, bold: true, color: C.accent3, valign: "middle" });
    txt(s, t, { x: 1.3, y, w: 6.8, h: 0.5, fontSize: 18, color: C.background1, valign: "middle" });
    txt(s, d, { x: 8.2, y, w: 1.9, h: 0.5, fontFace: MONO, fontSize: 12, color: "8FB5AA", valign: "middle" });
  });
  txt(s, "Questions?", { x: 10.0, y: 5.6, w: 2.8, h: 0.9, fontFace: THEME.headFontFace, fontSize: 36, italic: true, color: C.accent3, align: "right", valign: "middle" });
  s.addNotes("For the final version we plan six tasks. First, we add importance sampling and a simulated sense amplifier. Second, we add the slow and fast corners and 85 degrees. Third, we build a per-tensor criticality flag from sensitivity data. Fourth, we test Llama-3.2-1B and Qwen models in INT4. Fifth, we cross-check the energy with CACTI and NVSim. Sixth, we add faults in the KV cache. Thank you. We welcome your questions.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT, "slides:", n, "gpt2:", haveG2, "db int4:", haveDB4);
})();
