// Final deck. Run: node final/build/build_final.js   (pptxgenjs and apply_theme come from mid_eval/build)
const fs = require("fs");
const path = require("path");
const MID = path.join(__dirname, "..", "..", "mid_eval", "build");
const pptxgen = require(path.join(MID, "node_modules", "pptxgenjs"));
const { applyTheme } = require(path.join(MID, "apply_theme.js"));

const ROOT = path.join(__dirname, "..", "..");
const OUT = path.join(__dirname, "..", "AMCAS_Final.pptx");
const L = (f) => path.join(ROOT, "sram8t", "layout", "fig", f);
const V = (f) => path.join(ROOT, "v2", "figs", f);

const MAROON = "12352F", ORANGE = "E2582D", TEAL = "2F8F83", MUSTARD = "D9A93A", VIOLET = "6B5B95", TXT = "262626", BODY2 = "404040", CAP = "595959", FOOT = "8C8C8C", SI = "BFBFBF", DARK = "4D4D4D", HEADF = "E6EFEC";
const THEME = { name: "AMCAS Final", headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: "000000", lt1: "FFFFFF", dk2: MAROON, lt2: HEADF, accent1: MAROON, accent2: ORANGE, accent3: TEAL, accent4: MUSTARD, accent5: VIOLET, accent6: DARK, hlink: MAROON, folHlink: ORANGE } };
const TBDC = "B3361A";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: "Calibri", bodyFontFace: "Calibri" };
pres.title = "Approximate SRAM for Quantized Transformer Inference: a post-layout 8T fault model";
pres.author = "Hrishikesh Milind Gawas, Vedant Pahariya";
const FOOTER = "Advanced Memory Circuits and Systems  |  Final presentation: approximate 8T SRAM";
pres.defineSlideMaster({ title: "ACAD_TITLE", background: { color: "FFFFFF" },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.9, w: 6.9, h: 2.4, fontFace: "Calibri", fontSize: 34, color: MAROON, valign: "top", align: "left", margin: 0 }, text: "" } }] });
pres.defineSlideMaster({ title: "ACAD", background: { color: "FFFFFF" }, margin: [0.4, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85, fontFace: "Calibri", fontSize: 30, color: MAROON, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: FOOTER, options: { x: 0.6, y: 7.05, w: 8, h: 0.28, fontFace: "Calibri", fontSize: 9, color: FOOT, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.05, w: 0.5, h: 0.28, fontFace: "Calibri", fontSize: 9, color: FOOT, align: "right" } });

// ---------------------------------------------------------------- helpers
let n = 0, cur = "";
const NOTES = [];
const sec = (t) => { cur = t; pres.addSection({ title: t }); };
const slide = (m) => { n++; return pres.addSlide({ masterName: m || "ACAD", sectionTitle: cur }); };
function notes(s, t) { NOTES.push([n, t.trim().split(/\s+/).length]); s.addNotes(t.trim()); }
function txt(s, text, o) { s.addText(text, Object.assign({ isTextBox: true, margin: 0, fontFace: "Calibri", fontSize: 16, color: TXT, valign: "top" }, o)); }
function head(s, text, x, y, w) { txt(s, text, { x, y, w, h: 0.35, fontSize: 17, bold: true }); }
function cap(s, text, x, y, w, h) { txt(s, text, { x, y, w, h: h || 0.5, fontSize: 11, color: CAP }); }
// Split text on [[TBD:...]] tokens and draw those in red.
function rich(str) {
  return str.split(/(\[\[TBD:[^\]]*\]\])/).filter(Boolean).map((p) =>
    (p.startsWith("[[TBD") ? { text: p, options: { color: TBDC, bold: true } } : { text: p, options: {} }));
}
// One paragraph per item. The first run of each paragraph carries the bullet.
function paras(items, bulletOpt) {
  const runs = [];
  items.forEach((t, i) => rich(t).forEach((r, j, a) => {
    if (j === 0) r.options.bullet = bulletOpt || { indent: 18 };
    if (j === a.length - 1 && i < items.length - 1) r.options.breakLine = true;
    runs.push(r);
  }));
  return runs;
}
function bullets(s, items, x, y, w, h, size) {
  s.addText(paras(items), { x, y, w, h, fontFace: "Calibri", fontSize: size || 16, color: TXT, paraSpaceAfter: 8, margin: 0, valign: "top", isTextBox: true });
}
function table(s, data, x, y, w, colW, size) {
  const cell = (c, j, hdr) => {
    if (typeof c === "object") return c;
    if (!hdr && c.includes("[[TBD")) return { text: c, options: { color: TBDC, bold: true } };
    return { text: c, options: hdr ? { bold: true, fill: { color: HEADF } } : (j === 0 ? { bold: true } : {}) };
  };
  const rows = data.map((r, i) => r.map((c, j) => cell(c, j, i === 0)));
  s.addTable(rows, { x, y, w, colW, fontFace: "Calibri", fontSize: size || 13, color: TXT, border: { type: "solid", pt: 0.75, color: SI }, margin: [3, 6, 3, 6], valign: "middle", objectName: "table" });
}
function box(s, text, x, y, w, h, sub, fill) {
  s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: fill || "FFFFFF" }, line: { color: TEAL, width: 1 }, objectName: "flow box" });
  txt(s, sub ? [{ text, options: { breakLine: true, bold: true } }, { text: sub, options: { fontSize: 12, color: CAP } }] : text, { x, y, w, h, fontSize: 15, align: "center", valign: "middle" });
}
function arrow(s, x1, y1, x2, y2) { s.addShape(pres.shapes.LINE, { x: x1, y: y1, w: x2 - x1, h: y2 - y1, line: { color: "7F7F7F", width: 1.25, endArrowType: "triangle" }, objectName: "arrow" }); }
function pngSize(f) { const b = fs.readFileSync(f); return [b.readUInt32BE(16), b.readUInt32BE(20)]; }
const MISSING = [];
// Fit an image into a box and keep its aspect ratio. Draw a placeholder when the file is absent.
function img(s, f, x, y, mw, mh, alt) {
  if (fs.existsSync(f)) {
    const [pw, ph] = pngSize(f); const k = Math.min(mw / pw, mh / ph); const w = pw * k, h = ph * k;
    s.addImage({ path: f, x, y, w, h, altText: alt || path.basename(f) });
    return { w, h };
  }
  MISSING.push(path.basename(f));
  const h = Math.min(mh, mw * 0.5);
  s.addShape(pres.shapes.RECTANGLE, { x, y, w: mw, h, fill: { color: "F4F7F6" }, line: { color: SI, width: 1, dashType: "dash" }, objectName: "placeholder" });
  txt(s, [{ text: path.basename(f), options: { breakLine: true, bold: true } }, { text: "figure not yet generated", options: { fontSize: 11, color: CAP } }], { x, y, w: mw, h, align: "center", valign: "middle", fontSize: 14, color: CAP });
  return { w: mw, h };
}

// ================================================================ 1 title
sec("Introduction");
{
  const s = slide("ACAD_TITLE");
  s.addText("Approximate SRAM for Quantized Transformer Inference: a post-layout 8T fault model", { placeholder: "title" });
  txt(s, "Final presentation", { x: 0.6, y: 3.45, w: 6.9, h: 0.5, fontSize: 20, color: CAP });
  txt(s, [
    { text: "Hrishikesh Milind Gawas  (2024122006)", options: { bold: true, breakLine: true } },
    { text: "Vedant Pahariya  (20231XXXXX)", options: { bold: true, breakLine: true } },
    { text: "ECE2.414 Advanced Memory Circuits and Systems", options: { breakLine: true } },
    { text: "IIIT Hyderabad  |  Monsoon 2026" },
  ], { x: 0.6, y: 4.5, w: 6.9, h: 1.5, fontSize: 14, paraSpaceAfter: 3 });
  const r = img(s, L("cell.png"), 8.3, 0.9, 4.4, 5.0, "Layout of the 8T cell");
  cap(s, "Our 8T cell, drawn in sky130 (Magic layout).", 8.3, 0.95 + r.h, 4.4, 0.3);
  notes(s, "Good morning. We are Hrishikesh Gawas and Vedant Pahariya. This talk presents the final results of our AMCAS project. We built an 8T SRAM cell and a 128 by 64 array in sky130. From its post-layout simulation we made a fault model for low-voltage reads. We then injected those faults into DistilBERT and GPT-2 and measured accuracy against energy.");
}

// ================================================================ 2 motivation
{
  const s = slide();
  s.addText("Why approximate weight memory?", { placeholder: "title" });
  const X = 0.6, Y = 1.75;
  head(s, "(a) Energy per operation at 45 nm [1]", X, Y - 0.05, 6.2);
  [["8 KB SRAM read, 64 bits", 10, ORANGE], ["32-bit integer add", 0.1, TEAL]].forEach(([t, v, c], i) => {
    const w = 5.0 * (v / 10) + 0.04, y = Y + 0.6 + i * 1.0;
    txt(s, t, { x: X, y, w: 5.6, h: 0.3, fontSize: 13, color: BODY2 });
    s.addShape(pres.shapes.RECTANGLE, { x: X, y: y + 0.32, w, h: 0.38, fill: { color: c }, line: { type: "none" }, objectName: "bar" });
    txt(s, v + " pJ", { x: X + w + 0.1, y: y + 0.32, w: 1.2, h: 0.38, fontSize: 14, bold: true, valign: "middle" });
  });
  cap(s, "(b) One SRAM read costs 100 times one add. Figures from Horowitz, ISSCC 2014 [1].", X, Y + 2.7, 6.0);
  bullets(s, [
    "At batch size 1, the chip reads every weight once per token.",
    "So weight reads dominate the energy of one decode step.",
    "A lower array supply cuts the read energy with the square of the voltage.",
    "A lower supply also adds bit errors. INT8 and INT4 weights tolerate some of them.",
    "We ask how low the supply can go, and which bits need protection.",
  ], 7.0, 1.7, 5.7, 4.6);
  notes(s, "Horowitz measured the energy of basic operations at 45 nm. Reading 64 bits from an 8 kilobyte SRAM costs about 10 picojoules. A 32-bit integer add costs about 0.1 picojoule. At batch size one, the accelerator reads every weight once per token. So weight memory sets the energy. A lower array supply saves read energy but adds bit errors. We study that trade.");
}

// ================================================================ 3 what we built
{
  const s = slide();
  s.addText("What we built", { placeholder: "title" });
  table(s, [["#", "Deliverable", "Where it lives"],
    ["1", "Own 8T cell and a 128 × 64 array layout in sky130", "sram8t/layout"],
    ["2", "Post-layout hierarchical fault model: die, sub-array, column, cell", "v2/model"],
    ["3", "GPU fault injector for FP16, INT8 and INT4 weights", "v2/ml"],
    ["4", "Compiler criticality pass: which tensor and bit plane use Mode L", "v2/ml"],
    ["5", "Accuracy-versus-energy curves, with baselines", "final/report"]],
    0.6, 1.6, 12.1, [0.6, 8.7, 2.8], 15);
  txt(s, [{ text: "Two modes of one array. ", options: { bold: true, color: ORANGE } }, { text: "Mode H runs at 1.8 V with near-zero errors. Mode L runs at a lower supply, saves energy and adds errors. A flag selects the mode per tensor or per bit plane." }],
    { x: 0.6, y: 4.9, w: 12.1, h: 1.0, fontSize: 17 });
  notes(s, "We deliver five things. First, our own 8T cell and a full array layout. Second, a fault model built on post-layout simulation. Third, a GPU injector that applies the faults to stored weights. Fourth, a compiler pass that ranks tensors and bit planes by criticality. Fifth, accuracy-versus-energy curves with baselines. One array has two modes. Mode H keeps 1.8 volts. Mode L lowers the supply.");
}

// ================================================================ 4 cell
sec("Circuit");
{
  const s = slide();
  s.addText("Our read-decoupled 8T cell", { placeholder: "title" });
  const r = img(s, L("cell.png"), 0.6, 1.4, 5.0, 4.8, "8T cell layout");
  cap(s, "(a) Layout of the 8T cell: 3.78 × 3.55 µm.", 0.6, 1.45 + r.h, 5.0, 0.3);
  bullets(s, [
    "Six transistors form the write core. Two more form a read stack on a separate read bitline (RBL).",
    "The read stack gate is the storage node QB, so a read does not disturb the cell.",
    "All devices are sky130 1.8 V transistors with L = 0.15 µm.",
    "Area is 13.42 µm². The layout passes Magic DRC and netgen LVS.",
    "We used logic design rules. Thus the cell is about 7 times the foundry bitcell.",
  ], 6.1, 1.6, 6.6, 4.3);
  txt(s, "Sizing A (in the layout): PU 0.42, PD 0.64, PG 0.42, RPD 0.84, RAX 0.84 µm.", { x: 6.1, y: 6.1, w: 6.6, h: 0.5, fontSize: 13, color: CAP });
  notes(s, "The v1 macro used a dual-port cell that is not read-decoupled. We replaced it. Our cell has a six-transistor write core and a two-transistor read stack on its own read bitline. A read cannot flip the stored bit. The layout is 3.78 by 3.55 micrometers. It passes DRC and LVS. We used logic design rules, so the area is about seven times a foundry bitcell.");
}

// ================================================================ 5 array
{
  const s = slide();
  s.addText("The 128 × 64 array", { placeholder: "title" });
  const a = img(s, L("array_full.png"), 0.6, 1.4, 3.6, 4.9, "Full array layout");
  const b = img(s, L("array_4x4.png"), 4.5, 1.4, 3.6, 4.5, "4 by 4 array tile");
  cap(s, "(a) Full array.", 0.6, 1.45 + a.h, 3.6, 0.3);
  cap(s, "(b) 4 × 4 tile with shared rails.", 4.5, 1.45 + b.h, 3.6, 0.3);
  bullets(s, [
    "128 rows by 64 columns. Rows mirror about shared rails.",
    "A met2 strap column carries the supply.",
    "Size: 241.9 × 454.4 µm, which is 0.111 mm².",
    "No periphery layout and no dummy ring.",
    "The sky130 OpenRAM macros have no ECC, no spare rows or columns, and no trim bits.",
    "So we study ECC and polarity flags in the model only.",
  ], 8.5, 1.6, 4.2, 5.0, 15);
  notes(s, "The array has 128 rows and 64 columns. Neighboring rows mirror about shared rails. A metal-2 strap column carries the supply. The array measures 241.9 by 454.4 micrometers, or 0.111 square millimeters. We did not lay out the periphery. We also checked the sky130 OpenRAM macros. They have no ECC, no spare rows or columns, and no trim bits. We therefore study ECC in the model.");
}

// ================================================================ 6 MC table
{
  const s = slide();
  s.addText("Cell sign-off by Monte Carlo", { placeholder: "title" });
  table(s, [["VDD (V)", "A hold SNM", "A half-sel. SNM", "A write trip", "B hold SNM", "B half-sel. SNM", "B write trip"],
    ["1.8", "711 / 5.9", "372 / 6.7", "648 / 15.4", "701 / 5.5", "355 / 5.9", "714 / 13.3"],
    ["1.0", "423 / 5.7", "237 / 7.3", "203 / 14.6", "427 / 5.0", "224 / 6.7", "240 / 13.4"],
    ["0.9", "369 / 6.9", "221 / 7.5", "153 / 15.5", "376 / 5.9", "208 / 6.9", "187 / 14.1"],
    ["0.8", "312 / 7.7", "206 / 7.5", "103 / 14.8", "320 / 6.8", "192 / 6.9", "134 / 13.3"],
    ["0.7", "254 / 8.5", "189 / 7.0", "48 / 12.9", "263 / 7.8", "176 / 6.7", "77 / 11.5"]],
    0.6, 1.5, 12.1, [1.3, 1.8, 1.9, 1.8, 1.8, 1.9, 1.6], 14);
  cap(s, "(a) Mean / sigma in mV, 4000 samples per supply, 0 failures in every run. Sizing A: PG 0.42, PD 0.64 µm. Sizing B: PG 0.52, PD 0.84 µm.", 0.6, 4.35, 12.1, 0.5);
  bullets(s, [
    "Write margin limits Vmin. Sizing A stays above 5 sigma down to about 0.75 V.",
    "Sizing B stays above 5 sigma at 0.7 V. It costs area and 13 to 17 mV of half-select SNM.",
    "Read current is the same for both: 252, 24.9, 11.2, 3.48 and 0.64 µA at 1.8, 1.0, 0.9, 0.8 and 0.7 V.",
    "We chose sizing A for the layout.",
  ], 0.6, 4.95, 12.1, 1.9, 15);
  notes(s, "We ran 4000 Monte Carlo samples per supply for two sizings. The table lists mean and sigma of hold margin, half-select margin and write trip point. No sample failed. Write margin limits the minimum voltage. Sizing A stays above five sigma down to about 0.75 volts. Sizing B reaches 0.7 volts but costs area and half-select margin. We kept sizing A in the layout.");
}

// ================================================================ 7 fault model structure
sec("Fault model");
{
  const s = slide();
  s.addText("Hierarchical fault model", { placeholder: "title" });
  const Y = 1.5, H = 1.75, W = 2.7, G = 0.43;
  [
    ["Chip", "die-to-die shift z_G", "ss / ff corners = -3 / +3 sigma"],
    ["Sub-array", "systematic Vth shift", "4 mV sigma"],
    ["Column", "sense-amp offset o_col", "18 mV sigma, shared by 128 cells; leakage L_col from the other 127 cells' stored data"],
    ["Cell", "read current I_cell", "quantile table (MC + importance sampling); write time; retention"],
  ].forEach(([t, a, b], i) => {
    const x = 0.6 + i * (W + G);
    s.addShape(pres.shapes.RECTANGLE, { x, y: Y, w: W, h: H, fill: { color: i % 2 ? "FFFFFF" : HEADF }, line: { color: TEAL, width: 1 }, objectName: "level" });
    txt(s, [{ text: t, options: { bold: true, color: MAROON, fontSize: 17, breakLine: true } }, { text: a, options: { fontSize: 14, breakLine: true } }, { text: b, options: { fontSize: 12, color: CAP } }], { x: x + 0.1, y: Y + 0.1, w: W - 0.2, h: H - 0.2 });
    if (i < 3) arrow(s, x + W + 0.04, Y + H / 2, x + W + G - 0.04, Y + H / 2);
  });
  cap(s, "(a) Each level draws its own random numbers. Cells in one column share the sub-array and column terms, so their faults correlate.", 0.6, Y + H + 0.1, 12.1, 0.5);
  head(s, "Decision rule for one read", 0.6, 3.95, 8);
  s.addShape(pres.shapes.RECTANGLE, { x: 0.6, y: 4.4, w: 12.1, h: 0.75, fill: { color: "F4F7F6" }, line: { color: SI, width: 1 }, objectName: "rule" });
  txt(s, "The cell reads 0 if  (I_cell + L_col) · t_s / C_RBL  >  100 mV + o_col", { x: 0.8, y: 4.4, w: 11.7, h: 0.75, fontSize: 20, color: MAROON, align: "center", valign: "middle", italic: true });
  bullets(s, [
    "t_s = min(4 ns clock window, replica time). The replica tracks the nominal cell.",
    "100 mV is the swing the sense amplifier needs. C_RBL comes from the post-layout column.",
    "Write and hold use their own rules, drawn from the same variation terms.",
  ], 0.6, 5.35, 12.1, 1.5, 15);
  notes(s, "The model has four levels. A chip draws one die-to-die shift. The slow and fast corners sit at minus and plus three sigma. Each sub-array adds a systematic threshold shift of 4 millivolts. Each column adds a sense-amplifier offset of 18 millivolts, shared by its 128 cells, plus leakage from the other 127 cells. Each cell has its own read current. The rule compares the bitline swing with 100 millivolts plus the offset.");
}

// ================================================================ 8 validation + IS
{
  const s = slide();
  s.addText("Validation and importance sampling", { placeholder: "title" });
  const r = img(s, V("v2_validation.png"), 0.6, 1.4, 5.4, 4.9, "Model versus PEX column");
  cap(s, "(a) Read swing, model versus a 128-cell post-layout (PEX) column.", 0.6, 1.45 + r.h, 5.4, 0.5);
  bullets(s, [
    "The PEX column gives C_RBL of 140 to 152 fF.",
    "Over 60 points at 4 supplies, with mismatch on all 128 cells: mean swing error -0.6 %, worst case 7.7 %.",
    "Read-1 droop in the PEX column is below 1 mV. The model gives below 0.01 mV.",
    "Importance sampling showed a heavy lower tail of ln I_read.",
    "At 0.85 V, P(I < 0.6 I_nom) is 1.6e-9 by IS. A lognormal fit gives 3.8e-11.",
    "So the model uses a quantile table from MC plus IS, not a lognormal fit.",
  ], 6.4, 1.6, 6.3, 5.0, 15);
  notes(s, "We checked the model against a 128-cell column extracted from layout. The bitline capacitance is 140 to 152 femtofarads. Over 60 points with mismatch on every cell, the mean error of the read swing is minus 0.6 percent. Importance sampling shows the lower tail of read current is heavier than lognormal. At 0.85 volts the tail probability is 1.6e-9, against 3.8e-11 for a lognormal. So we use an empirical quantile table.");
}

// ================================================================ 9 BER vs V
{
  const s = slide();
  s.addText("Bit error rate versus supply", { placeholder: "title" });
  const r = img(s, V("v2_fault_model.png"), 0.6, 1.4, 8.2, 3.4, "BER versus VDD per corner");
  cap(s, "(a) Bit error rate and read energy against supply, per corner.", 0.6, 1.45 + r.h, 8.2, 0.4);
  table(s, [["VDD (V)", "BER tt 27 °C", "BER ss 27 °C", "BER ff 27 °C", "E / bit"],
    ["1.00", "2.7e-7", "9.6e-7", "9.9e-8", "0.352"],
    ["0.90", "2.3e-6", "7.2e-2", "5.4e-7", "0.295"],
    ["0.85", "3.1e-4", "4.8e-1", "1.9e-6", "0.258"]], 0.6, 5.3, 8.2, [1.4, 1.9, 1.9, 1.9, 1.1], 13);
  bullets(s, [
    "Vmin at tt 27 °C is about 0.85 V, with BER 3e-4.",
    "Slow-corner chips need about 0.1 V more.",
    "Read energy at 0.85 V is 0.26 times the 1.8 V value.",
    "Write and hold do not limit at 0.8 V and above.",
    "Read sensing sets the error rate.",
  ], 9.2, 1.6, 3.5, 5.0, 15);
  notes(s, "This figure shows bit error rate against supply for the typical, slow and fast corners. At the typical corner and 27 degrees, the minimum voltage is about 0.85 volts, with a bit error rate near 3e-4. Slow-corner chips need about 0.1 volt more. Read energy at 0.85 volts is 0.26 of the 1.8-volt value. Write and hold do not limit at 0.8 volts and above. Read sensing sets the error rate.");
}

// ================================================================ 10 retention
{
  const s = slide();
  s.addText("Retention mode R", { placeholder: "title" });
  const X = 0.6;
  box(s, "Idle", X, 1.6, 2.8, 1.0, "cells at 0.4 V", HEADF);
  box(s, "Access", X + 3.2, 1.6, 2.8, 1.0, "row at 1.8 V", "FBE3DA");
  arrow(s, X + 2.84, 2.1, X + 3.16, 2.1);
  cap(s, "(a) Idea from the Team 1 deck: lower only the idle cell supply. Access happens at 1.8 V.", X, 2.75, 6.0, 0.6);
  table(s, [["Result", "27 °C", "85 °C"],
    ["Leakage per cell, 1.8 V", "53.0 pW", "1031 pW"],
    ["Leakage per cell, 0.4 V", "2.57 pW", "70.5 pW"],
    ["Leakage power reduction", "20.6×", "14.6×"],
    ["States lost in 4000 MC runs", "0", "0"]], X, 3.6, 6.0, [3.0, 1.5, 1.5], 14);
  bullets(s, [
    "No state is lost at 0.4 V at any corner.",
    "One 1.8 V bit read costs 161 fJ.",
    "That equals 3.0 ms of cell leakage at 27 °C, or 0.16 ms at 85 °C.",
    "So mode R pays off for tensors that sit idle longer than a few milliseconds.",
    "Mode R saves leakage. Mode L saves read energy. The two combine.",
  ], 7.1, 1.6, 5.6, 4.8, 15);
  notes(s, "Team 1 proposed a retention mode. Idle cells sit at 0.4 volts and rows rise to 1.8 volts for access. We simulated it. No state was lost in 4000 Monte Carlo runs at any corner. Leakage power drops 20.6 times at 27 degrees and 14.6 times at 85 degrees. One bit read at 1.8 volts costs as much as 3.0 milliseconds of cell leakage. Retention mode R and Mode L combine.");
}

// ================================================================ 11 premise
sec("Results");
{
  const s = slide();
  s.addText("Premise test: which data can fail?", { placeholder: "title" });
  const r = img(s, V("v2_premise.png"), 0.6, 1.4, 6.2, 4.4, "Premise test accuracy versus BER");
  cap(s, "(a) DistilBERT emotion accuracy under uniform random flips, 3 fault maps.", 0.6, 1.45 + r.h, 6.2, 0.5);
  table(s, [["Accuracy (%)", "1e-6", "1e-5", "1e-3"],
    ["INT8 weights", "92.2", "92.2", "92.6"],
    ["FP16 weights", "25.5", "15.0", "24.3"],
    ["FP16 activations", "88.7", "64.7", "18.1"],
    ["FP16 LayerNorm + bias", "92.3", "76.3", "25.2"]], 7.1, 1.6, 5.6, [2.6, 1.0, 1.0, 1.0], 13);
  bullets(s, [
    "INT8 weights hold to BER 1e-3.",
    "FP16 weights fail at 1e-7. FP16 activations fail at 1e-6 to 1e-5.",
    "LayerNorm and bias fail at 1e-5.",
    "So FP16 parameters stay in Mode H. Only quantized weights use Mode L.",
  ], 7.1, 3.9, 5.6, 2.9, 15);
  notes(s, "Before we build a policy, we test which data tolerate bit flips. We flip bits uniformly in DistilBERT and measure accuracy. INT8 weights hold up to a bit error rate of 1e-3. FP16 weights fail at 1e-7 because of exponent flips. FP16 activations fail at 1e-6 to 1e-5. LayerNorm and bias fail at 1e-5. So all FP16 parameters stay in Mode H.");
}

// ================================================================ 12 profile
{
  const s = slide();
  s.addText("Sensitivity profile: KL per tensor and bit", { placeholder: "title" });
  const a = img(s, V("v2_distilbert_profile.png"), 0.6, 1.4, 6.0, 3.2, "DistilBERT profile");
  const b = img(s, V("v2_gpt2_profile.png"), 6.8, 1.4, 6.0, 3.2, "GPT-2 profile");
  cap(s, "(a) DistilBERT: KL divergence of the output, per tensor and bit.", 0.6, 1.45 + a.h, 6.0, 0.4);
  cap(s, "(b) GPT-2: the same measurement.", 6.8, 1.45 + b.h, 6.0, 0.4);
  bullets(s, [
    "We flip one bit plane of one tensor and measure KL against the clean output.",
    "KL rises about 4.8 times per bit step toward the MSB for DistilBERT, and about 2.9 times for GPT-2.",
    "DistilBERT: bit 7 gives KL 0.51. Bit 0 gives 9e-6.",
    "GPT-2: the MSBs of the tied wte matrix dominate.",
  ], 0.6, 5.0, 12.1, 1.9, 15);
  notes(s, "The profile flips one bit plane of one tensor and measures the KL divergence of the output. KL rises about 4.8 times per bit step toward the most significant bit for DistilBERT. For GPT-2 the factor is about 2.9. In DistilBERT, bit 7 gives a KL of 0.51 and bit 0 gives 9e-6. In GPT-2, the most significant bits of the tied embedding matrix dominate. This ranking drives the compiler.");
}

// ================================================================ 13 corr vs iid
{
  const s = slide();
  s.addText("Correlated versus independent faults", { placeholder: "title" });
  const a = img(s, V("v2_distilbert_corr_vs_iid.png"), 2.0, 1.3, 9.2, 3.3, "DistilBERT correlated vs iid");
  cap(s, "(a) DistilBERT, accuracy against supply. Bars: 95 % CI over 10 fault maps.", 2.0, 1.33 + a.h, 9.2, 0.35);
  bullets(s, [
    "Same mean BER, two fault structures: correlated (our model) and independent (iid).",
    "DistilBERT INT8 at 0.84 V (BER 4.5e-3): correlated 84.9 %, iid 88.3 %. Worst map: 72.8 % against 81.0 %.",
    "So iid injection is optimistic at the cliff, and correlation doubles the spread between maps. At 0.85 V and above both stay at clean accuracy.",
    "GPT-2 collapses under both models from 0.9 V down. One flip is enough, so the fault structure does not matter there (slide 15).",
  ], 0.6, 5.15, 12.1, 1.9, 15);
  notes(s, "Most earlier work injects independent faults. Our model produces correlated faults, because cells in one column share a sense-amplifier offset and a systematic threshold shift. We compare both at the same mean bit error rate. For DistilBERT at 0.84 volts, correlated faults give 84.9 percent and independent faults give 88.3 percent. The worst map drops to 72.8 percent against 81.0. So independent injection is optimistic near the cliff. GPT-2 collapses under both models, because a single flip in one embedding element is enough.");
}

// ================================================================ 14 compiler + pareto DistilBERT
{
  const s = slide();
  s.addText("Compiler and Pareto front: DistilBERT", { placeholder: "title" });
  const r = img(s, V("v2_distilbert_pareto.png"), 6.4, 1.4, 6.3, 4.6, "DistilBERT Pareto front");
  cap(s, "(a) Accuracy against relative read energy.", 6.4, 1.45 + r.h, 6.3, 0.4);
  head(s, "Criticality pass", 0.6, 1.5, 5.6);
  bullets(s, [
    "Input: the KL profile per tensor and bit plane.",
    "Rank each (tensor, bit plane) slice by KL per stored bit.",
    "Keep the top slices in Mode H until the robust budget B (5 to 30 % of bits) is used.",
    "Baselines: uniform scaling, MSB in Mode H, per-layer boost, SEC-DED, polarity flag.",
    "At tt, uniform 0.85 V keeps 92.8 % (clean 92.3 %) at 0.258x energy.",
    "At 0.84 V uniform loses 7.2 points. The compiler with B = 10 % keeps 92.4 % at 0.321x. Per-layer boost gives 89.3 %.",
  ], 0.6, 1.95, 5.6, 4.8, 15);
  notes(s, "The compiler ranks every tensor and bit-plane slice by its KL cost per stored bit. It keeps the top slices in Mode H until the robust budget is used. At the typical corner DistilBERT tolerates uniform scaling to 0.85 volts at 0.258 of the energy. At 0.84 volts uniform scaling loses 7.2 points. The compiler with a 10 percent budget keeps 92.4 percent. A per-layer boost with the same budget gives 89.3.");
}

// ================================================================ 15 pareto GPT-2
{
  const s = slide();
  s.addText("Pareto front: GPT-2", { placeholder: "title" });
  const r = img(s, V("v2_gpt2_pareto.png"), 0.6, 1.4, 7.4, 4.8, "GPT-2 Pareto front");
  cap(s, "(a) WikiText-2 perplexity against relative read energy.", 0.6, 1.45 + r.h, 7.4, 0.4);
  bullets(s, [
    "Clean WikiText-2 perplexity: FP16 31.0, INT8 32.1, INT4 35.3.",
    "Read faults only turn 0 into 1, so each fault raises a weight.",
    "One MSB flip in wte on hidden dim 496 lifts one token's logit by 113 at every position.",
    "Fix: keep 4 outlier dims of wte in Mode H (0.2 % of bits).",
    "B = 10 % plus outlier dims: ppl 33.2 at 0.339x (0.86 V). Greedy alone needs B = 30 %: 0.485x.",
    "INT4: ppl 36.5 at 0.224x.",
  ], 8.4, 1.6, 4.3, 5.0, 15);
  notes(s, "This slide shows the GPT-2 front. Clean WikiText-2 perplexity is 31.0 for FP16, 32.1 for INT8 and 35.3 for INT4. GPT-2 collapses at a bit error rate of 2e-6. Read faults only turn a stored 0 into a 1, so each fault raises a weight. The embedding is tied to the output head, and hidden dimension 496 is large. One high-bit flip there lifts one token's logit by 113 everywhere. Protecting four such dimensions costs 0.2 percent. With a 10 percent budget, INT8 perplexity is 33.2 at 0.339 of the energy.");
}

// ================================================================ 16 chip population
{
  const s = slide();
  s.addText("Chip population and die-to-die variation", { placeholder: "title" });
  const r = img(s, V("v2_d2d.png"), 0.6, 1.4, 7.0, 4.6, "Die-to-die population");
  cap(s, "(a) Accuracy across a population of simulated chips at fixed supply.", 0.6, 1.45 + r.h, 7.0, 0.4);
  bullets(s, [
    "Each chip draws its own z_G. Slow chips need a higher supply.",
    "A single supply for all chips wastes energy or loses accuracy.",
    "30 chips at 0.90 V: 29 stay within 1 point. The slowest (z_G = -2.3) drops to 80.4 %. B = 10 % keeps all 30.",
    "Only 47 % of chips reach BER 3.2e-4 at 0.85 V.",
    "Vmin per chip: 0.862 V mean, 0.935 V at -3 sigma.",
    "Per-chip trim saves 16 % read energy against one worst-case supply.",
  ], 8.0, 1.6, 4.7, 5.0, 15);
  notes(s, "Real chips differ. Each simulated chip draws its own die-to-die shift. Slow chips need a higher supply to reach the same error rate. A single supply for all chips either wastes energy on fast chips or loses accuracy on slow chips. At 0.9 volts, 29 of 30 chips stay within one point. The slowest drops to 80.4 percent. The compiler with a 10 percent budget keeps all 30. Only 47 percent of chips reach the target error rate at 0.85 volts. A per-chip trim saves 16 percent of read energy.");
}

// ================================================================ 17 ECC + polarity
{
  const s = slide();
  s.addText("ECC and polarity flag", { placeholder: "title" });
  bullets(s, [
    "SEC-DED (72,64) corrects one error and detects two in each 64-bit word.",
    "At 0.84 V many rows hold two or more errors, so ECC cuts BER only 2.6 times there.",
    "Polarity flag: store a sub-array inverted when most of its bits are 0, since only stored 0s fail.",
    "The OpenRAM sky130 macros have neither feature, so we test both in the fault injector.",
  ], 0.6, 1.6, 6.0, 4.6, 16);
  table(s, [["Setting", "Result"],
    ["SEC-DED, BER after ECC", "0.85 V: 3.2e-4 to 1.7e-5. 0.84 V: 4.5e-3 to 1.7e-3"],
    ["SEC-DED, accuracy at 0.84 V", "DistilBERT 92.0 % (85.1 % without). GPT-2 still collapses"],
    ["ECC overhead", "+12.5 % cells and read energy. Codec not modeled"],
    ["Polarity flag, BER", "About 4 % lower. Bit planes are near half zeros"],
    ["Polarity flag, accuracy", "No Vmin gain. 63.1 % at 0.84 V: errors go both ways"]],
    6.9, 1.6, 5.8, [2.5, 3.3], 13);
  notes(s, "We test two protection ideas. SEC-DED corrects one error in each 64-bit word. The polarity flag inverts a sub-array that holds mostly zeros. ECC cuts the error rate 19 times at 0.85 volts but only 2.6 times at 0.84, where rows hold several errors. It lifts DistilBERT to 92.0 percent at 0.84 volts for 12.5 percent more cells. The polarity flag barely changes the error rate, because the bit planes hold about half zeros. It makes errors go both ways, and accuracy at 0.84 volts falls to 63.1 percent.");
}

// ================================================================ 18 prior work
sec("Comparison");
{
  const s = slide();
  s.addText("Comparison with prior work", { placeholder: "title" });
  table(s, [["Work", "Criticality decided by", "Protection unit", "Cell", "Fault model", "Workload"],
    ["Chang et al., TCSVT 2011 [2]", "Bit significance (fixed)", "MSB bit planes", "Hybrid 6T / 8T", "Independent, MC cell failure", "Video"],
    ["Frustaci et al., JSSC 2015 [3]", "Bit significance, at run time", "Bit position", "28 nm test chip", "Measured silicon", "Image processing"],
    ["Chandramoorthy et al., HPCA 2019 [4]", "Voltage chosen per network", "Whole memory", "6T", "Per-chip fault maps, nested in VDD", "CNNs"],
    ["Stutz et al., MLSys 2021, TPAMI 2023 [5]", "No protection; robust training", "Whole model", "Not modeled", "Random and profiled bit errors", "CNNs"],
    [{ text: "This work", options: { bold: true, color: ORANGE } }, "KL profile per tensor and bit, compiler", "Tensor × bit plane", "Own 8T, post-layout", "Hierarchical, correlated", "DistilBERT, GPT-2"]],
    0.6, 1.5, 12.1, [2.6, 2.3, 1.7, 1.6, 2.3, 1.6], 12);
  cap(s, "Entries for other work come from their abstracts and main text. We list the main design choice of each paper.", 0.6, 5.5, 12.1, 0.4);
  notes(s, "This table compares our work with four earlier lines. Chang and Frustaci protect bits by fixed significance. Chandramoorthy uses per-chip fault maps and picks one voltage per network. Stutz trains the model to tolerate errors and adds no protection. Our work decides criticality from measured KL per tensor and bit, protects at bit-plane level, uses our own post-layout cell, and models correlated faults on transformers.");
}

// ================================================================ 19 limitations
{
  const s = slide();
  s.addText("Limitations", { placeholder: "title" });
  bullets(s, [
    "The sense-amplifier offset of 18 mV comes from a Pelgrom estimate. We did not simulate it.",
    "Periphery energy scales from the OpenRAM .lib numbers. We did not lay out the periphery.",
    "The cell uses logic design rules, so its area is about 7 times a foundry bitcell.",
    "We simulated tt, ss and ff corners at 27 °C and tt at 85 °C only.",
    "We fault weights only. The KV cache and activations stay error-free.",
    "ECC and the polarity flag exist in the model, not in a macro.",
    "The energy model counts weight reads. It leaves out the rest of the accelerator.",
    "GPT-2 uses 2 to 4 maps per point. Perplexity is capped at e^20.",
  ], 0.6, 1.6, 12.1, 5.0, 17);
  notes(s, "We list the limits plainly. The sense-amplifier offset is a Pelgrom estimate, not a simulation. Periphery energy scales from OpenRAM library numbers because we did not lay out the periphery. The cell uses logic rules, so it is about seven times a foundry cell. We simulated three corners at 27 degrees and one at 85 degrees. We fault weights only. The energy model counts weight reads.");
}

// ================================================================ 20 conclusion
{
  const s = slide();
  s.addText("Conclusions", { placeholder: "title" });
  s.addText(paras([
    "We drew an 8T cell and a 128 × 64 array in sky130. Both pass DRC and LVS.",
    "A post-layout fault model gives a Vmin near 0.85 V at tt 27 °C. Read energy there is 0.26 times the 1.8 V value.",
    "INT8 and INT4 weights tolerate bit errors that break FP16, so only they use Mode L.",
    "DistilBERT keeps clean accuracy at 0.258x energy. GPT-2 needs the compiler plus 4 outlier dims: 0.339x (INT8) and 0.224x (INT4).",
    "Correlated faults double the spread near the cliff. Per-chip trim saves 16 %. ECC helps. The polarity flag does not.",
  ], { type: "number" }), { x: 0.6, y: 1.6, w: 12.1, h: 4.0, fontFace: "Calibri", fontSize: 18, color: TXT, paraSpaceAfter: 14, margin: 0, valign: "top", isTextBox: true });
  txt(s, "Thank you. Questions?", { x: 0.6, y: 5.8, w: 8, h: 0.6, fontSize: 26, color: ORANGE });
  notes(s, "We close with the main points. We built an 8T cell and array that pass DRC and LVS. The post-layout fault model gives a minimum voltage near 0.85 volts at the typical corner, with read energy at 0.26 of the full-supply value. Quantized weights tolerate the errors and FP16 parameters do not. DistilBERT keeps clean accuracy at 0.258 of the energy. GPT-2 needs the compiler and four protected outlier dimensions, and reaches 0.339 for INT8. Thank you. We welcome your questions.");
}

// ================================================================ 21 references
{
  const s = slide();
  s.addText("References", { placeholder: "title" });
  const R = [
    "[1] M. Horowitz, \"Computing's energy problem (and what we can do about it),\" Proc. IEEE ISSCC, 2014.",
    "[2] M. Chang, P. Mohapatra and K. Roy, \"A priority-based 6T/8T hybrid SRAM architecture for aggressive voltage scaling in video applications,\" IEEE TCSVT, 2011.",
    "[3] F. Frustaci et al., \"SRAM for error-tolerant applications with dynamic energy-quality management in 28 nm CMOS,\" IEEE JSSC, 2015.",
    "[4] N. Chandramoorthy et al., \"Resilient low voltage accelerators for high energy efficiency,\" Proc. IEEE HPCA, 2019.",
    "[5] D. Stutz et al., \"Bit error robustness for energy-efficient DNN accelerators,\" MLSys 2021; \"Random and adversarial bit error robustness,\" IEEE TPAMI, 2023.",
    "[6] S. Mukhopadhyay, H. Mahmoodi and K. Roy, \"Modeling of failure probability and statistical design of SRAM array for yield enhancement in nanoscaled CMOS,\" IEEE TCAD, 2005.",
    "[7] G. Chen, D. Sylvester, D. Blaauw and T. Mudge, \"Yield-driven near-threshold SRAM design,\" IEEE TVLSI, 2010.",
    "[8] K. Agarwal and S. Nassif, \"The impact of random device variation on SRAM cell stability in sub-90-nm CMOS technologies,\" IEEE TVLSI, 2007.",
    "[9] E. Seevinck, F. List and J. Lohstroh, \"Static-noise margin analysis of MOS SRAM cells,\" IEEE JSSC, 1987.",
    "[10] N. Verma and A. Chandrakasan, \"A 256 kb 65 nm 8T subthreshold SRAM employing sense-amplifier redundancy,\" IEEE JSSC, 2008.",
    "[11] T.-H. Kim, J. Liu, J. Keane and C. Kim, \"A 0.2 V, 480 kb subthreshold SRAM with 1 k cells per bitline,\" IEEE JSSC, 2008.",
    "[12] L. T. Pang and B. Nikolic, \"Measurements and analysis of process variability in 90 nm CMOS,\" IEEE JSSC, 2009.",
    "[13] H. Qin, Y. Cao, D. Markovic, A. Vladimirescu and J. Rabaey, \"SRAM leakage suppression by minimizing standby supply voltage,\" Proc. ISQED, 2004.",
    "[14] S. Yang and B. Murmann, \"SRAM voltage scaling for energy-efficient convolutional neural networks,\" Proc. ISQED, 2017.",
    "[15] A. Salami, O. Unsal and A. Cristal, \"Comprehensive evaluation of supply voltage underscaling in FPGA on-chip memories,\" Proc. IEEE/ACM MICRO, 2018.",
  ];
  s.addText(R.map((t, i) => ({ text: t, options: { breakLine: i < R.length - 1 } })), { x: 0.6, y: 1.3, w: 12.1, h: 5.6, fontFace: "Calibri", fontSize: 11, color: TXT, paraSpaceAfter: 4, margin: 0, valign: "top", isTextBox: true });
  notes(s, "This slide lists the references we cite. Circuit results come from our own ngspice simulations with the SKY130 PDK, from the layouts in the sram8t folder, and from the fault injector in the v2 folder. Prior work on cell failure models is Mukhopadhyay, Chen, and Agarwal with Nassif. Prior work on bit errors in neural networks is Chandramoorthy and Stutz.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT, "slides:", n);
  console.log("notes outside 50-90 words:", JSON.stringify(NOTES.filter(([, w]) => w < 50 || w > 90)));
  console.log("missing images:", [...new Set(MISSING)].join(", "));
})();
