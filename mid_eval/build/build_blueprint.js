// Mid-evaluation deck, "engineering blueprint" design (Presenton design #8, rebuilt natively in pptxgenjs).
// Run: node build_blueprint.js   (reads ../../v1 results; pending items show as dashed placeholders)
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require("./apply_theme.js");

const V1 = path.join(__dirname, "..", "..", "v1");
const OUT = path.join(__dirname, "..", "AMCAS_MidEval_v1.pptx");
const TOTAL = 15;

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
const pick = (R, f) => R.filter(f).map((r) => r.value);
const DB = rows("distilbert"), G2 = rows("gpt2");
const clean = (R, fmt) => mean(pick(R, (r) => r.exp === "clean" && r.fmt === fmt));
const uni = (R, fmt, ber, st) => st(pick(R, (r) => r.exp === "uniform" && r.fmt === fmt && Math.abs(r.ber / ber - 1) < 1e-6));
const sv = (R, fmt, pol, V, st) => st(pick(R, (r) => r.exp === "sram" && r.fmt === fmt && r.policy === pol && Math.abs(r.V - V) < 1e-6));
const relE = (R, fmt, pol, V) => {
  const r = R.find((x) => x.exp === "sram" && x.fmt === fmt && x.policy === pol && Math.abs(x.V - V) < 1e-6);
  const r8 = R.find((x) => x.exp === "sram" && x.fmt === "int8");
  if (!r || !r8) return null;
  const eH = pm(1.8).E_read_bit_pJ, eL = pm(V).E_read_bit_pJ;
  return (r.total_bits * (r.frac_H * eH + (1 - r.frac_H) * eL)) / (r8.total_bits * eH);
};
const POLV = [1.1, 1.0, 0.9, 0.85, 0.8];
const have = (R, fmt) => POLV.every((v) => sv(R, fmt, "allL", v, mean) !== null);
const haveDB4 = have(DB, "int4"), haveG8 = have(G2, "int8"), haveG4 = have(G2, "int4");
const pct = (x) => (x === null ? "n/a" : (100 * x).toFixed(1) + " %");
const ppl = (x) => (x === null ? "n/a" : x > 1e4 ? "fails (> 10^4)" : x.toFixed(1));
const ex = (x) => (x === null ? "n/a" : x.toFixed(2) + "x");
const sci = (x) => { if (!x) return "0"; const e = Math.floor(Math.log10(x)); return `${(x / 10 ** e).toFixed(1)}e${e}`; };

// ------------------------------------------------------------------ design tokens (Presenton "SHEET n OF N - engineering blueprint")
const BP = "08263F", LINE = "DCE9F5", SOFT = "AFC6DB", DIM = "5F84A6", AMBER = "FFB020", RED = "E03A3A", PANEL = "0B2E4C", CYAN = "62C3F0";
const THEME = {
  name: "Blueprint Sheet",
  headFontFace: "Bahnschrift",
  bodyFontFace: "Segoe UI",
  colors: { dk1: BP, lt1: LINE, dk2: "0E3557", lt2: SOFT, accent1: AMBER, accent2: CYAN, accent3: LINE, accent4: "7FA0BC", accent5: DIM, accent6: RED, hlink: CYAN, folHlink: AMBER },
};
const MONO = "Consolas";
const GRID = path.join(__dirname, "bp_grid.png");

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "AMCAS mid-evaluation: precision-scalable SRAM";
pres.author = "Hrishikesh Milind Gawas, Vedant Pahariya";
const C = pres.SchemeColor;

// frame + ticks + drafting title block, shared by every layout
function frameObjects() {
  const o = [];
  o.push({ rect: { x: 0.25, y: 0.25, w: 12.833, h: 7.0, fill: { type: "none" }, line: { color: DIM, width: 0.75 } } });
  for (let x = 0.75; x < 13.0; x += 0.5) {
    o.push({ line: { x, y: 0.25, w: 0, h: 0.09, line: { color: DIM, width: 0.75 } } });
    o.push({ line: { x, y: 7.16, w: 0, h: 0.09, line: { color: DIM, width: 0.75 } } });
  }
  for (let y = 0.75; y < 7.2; y += 0.5) {
    o.push({ line: { x: 0.25, y, w: 0.09, h: 0, line: { color: DIM, width: 0.75 } } });
    o.push({ line: { x: 12.993, y, w: 0.09, h: 0, line: { color: DIM, width: 0.75 } } });
  }
  // title block, bottom-right
  const X = 9.23, Y = 6.6, W = 3.853, H = 0.65;
  o.push({ rect: { x: X, y: Y, w: W, h: H, fill: { color: BP }, line: { color: DIM, width: 0.75 } } });
  o.push({ line: { x: X, y: Y + 0.3, w: W, h: 0, line: { color: DIM, width: 0.5 } } });
  o.push({ line: { x: X + 1.45, y: Y + 0.3, w: 0, h: 0.35, line: { color: DIM, width: 0.5 } } });
  o.push({ line: { x: X + 2.3, y: Y + 0.3, w: 0, h: 0.35, line: { color: DIM, width: 0.5 } } });
  const t = (text, x, y, w, extra) => o.push({ text: { text, options: Object.assign({ x, y, w, h: 0.3, fontFace: MONO, fontSize: 8.5, color: SOFT, margin: 0.04, valign: "middle" }, extra || {}) } });
  t("PROJECT  SRAM-Q / ECE2.414 AMCAS MID-EVAL", X, Y, W);
  t("SHEET", X, Y + 0.32, 0.55);
  t(`OF ${TOTAL}`, X + 0.9, Y + 0.32, 0.55);
  t("REV v1", X + 1.45, Y + 0.32, 0.85);
  t("13 NOV 2026", X + 2.3, Y + 0.32, 1.55);
  return o;
}
const SLIDE_NO = { x: 9.23 + 0.5, y: 6.97, w: 0.4, h: 0.24, fontFace: MONO, fontSize: 8.5, color: AMBER, bold: true, align: "center", margin: 0 };

pres.defineSlideMaster({
  title: "BP_TITLE",
  background: { path: GRID },
  objects: [...frameObjects(),
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.75, w: 7.2, h: 2.3, fontFace: THEME.headFontFace, fontSize: 38, bold: true, color: LINE, valign: "top", align: "left", margin: 0 }, text: "" } }],
  slideNumber: SLIDE_NO,
});
pres.defineSlideMaster({
  title: "BP_CONTENT",
  background: { path: GRID },
  margin: [0.5, 0.6, 0.8, 0.6],
  objects: [...frameObjects(),
    { placeholder: { options: { name: "title", type: "title", x: 0.65, y: 0.78, w: 12.0, h: 0.75, fontFace: THEME.headFontFace, fontSize: 30, bold: true, color: LINE, valign: "top", align: "left", margin: 0 }, text: "" } }],
  slideNumber: SLIDE_NO,
});

// ------------------------------------------------------------------ helpers
let n = 0;
function label(s, text, x, y, w, color, size) { s.addText(text, { x, y, w, h: 0.3, fontFace: MONO, fontSize: size || 11, color: color || AMBER, bold: true, margin: 0, isTextBox: true, objectName: "label" }); }
function kicker(s, text) { label(s, `${String(n).padStart(2, "0")} / ${text.toUpperCase()}`, 0.65, 0.45, 9); }
function panel(s, x, y, w, h, name, dashed) { s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: PANEL, transparency: 25 }, line: { color: dashed ? AMBER : "8FB3D1", width: 0.75, dashType: dashed ? "dash" : "solid" }, objectName: name || "panel" }); }
function txt(s, text, o) { s.addText(text, Object.assign({ isTextBox: true, margin: 0, color: LINE, fontSize: 16, valign: "top", fontFace: "Segoe UI" }, o)); }
function big(s, text, x, y, w, color, size) { txt(s, text, { x, y, w, h: 0.75, fontFace: THEME.headFontFace, fontSize: size || 32, bold: true, color: color || AMBER }); }
function arrow(s, x1, y1, x2, y2, both, color) {
  s.addShape(pres.shapes.LINE, { x: x1, y: y1, w: x2 - x1, h: y2 - y1, line: { color: color || SOFT, width: 1, endArrowType: "triangle", beginArrowType: both ? "triangle" : undefined }, objectName: both ? "dimension arrow" : "arrow" });
}
function dimV(s, x, y1, y2, text) { arrow(s, x, y1, x, y2, true, AMBER); s.addText(text, { x: x - 0.95, y: (y1 + y2) / 2 - 0.15, w: 0.85, h: 0.3, fontFace: MONO, fontSize: 10, color: AMBER, align: "right", margin: 0, isTextBox: true }); }
function dimH(s, x1, x2, y, text) { arrow(s, x1, y, x2, y, true, AMBER); s.addText(text, { x: x1, y: y + 0.08, w: x2 - x1, h: 0.3, fontFace: MONO, fontSize: 10, color: AMBER, align: "center", margin: 0, isTextBox: true }); }
function pending(s, x, y, w, h, text) {
  panel(s, x, y, w, h, "pending placeholder", true);
  txt(s, text, { x: x + 0.2, y, w: w - 0.4, h, fontFace: MONO, fontSize: 13, color: AMBER, align: "center", valign: "middle" });
}
const axis = () => ({
  catAxisLabelColor: SOFT, valAxisLabelColor: SOFT, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 11, valAxisLabelFontSize: 11,
  valGridLine: { color: "1E4566", size: 0.75 }, catGridLine: { style: "none" }, catAxisLineColor: DIM, valAxisLineColor: DIM,
  legendFontFace: "+mn-lt", legendFontSize: 11, legendColor: LINE, titleFontFace: "+mn-lt", titleColor: LINE, titleFontSize: 13,
  catAxisTitleFontFace: "+mn-lt", valAxisTitleFontFace: "+mn-lt", catAxisTitleColor: SOFT, valAxisTitleColor: SOFT, catAxisTitleFontSize: 11, valAxisTitleFontSize: 11,
  plotArea: { fill: { color: PANEL, transparency: 30 } },
});
const tableOpts = (x, y, w, colW) => ({ x, y, w, colW, fontFace: "Segoe UI", fontSize: 13, color: LINE, border: { type: "solid", pt: 0.75, color: "3E6A8F" }, fill: { color: PANEL }, margin: [3, 6, 3, 6], valign: "middle", objectName: "table" });
const hdr = (cells) => cells.map((t) => ({ text: t, options: { bold: true, fontFace: MONO, fontSize: 11, color: AMBER, fill: { color: "0E3557" } } }));
const slide = (master) => { n++; return pres.addSlide({ masterName: master || "BP_CONTENT", sectionTitle: currentSection }); };
let currentSection = "";
const sec = (t) => { currentSection = t; pres.addSection({ title: t }); };

// ================================================================== 1 title
sec("Opening");
{
  const s = slide("BP_TITLE");
  label(s, "ECE2.414 ADVANCED MEMORY CIRCUITS AND SYSTEMS  /  MID-EVALUATION", 0.8, 1.2, 8.5);
  s.addText("Precision-scalable SRAM for quantized transformer inference", { placeholder: "title" });
  txt(s, "One 8T array, two operating modes, set per tensor", { x: 0.8, y: 4.15, w: 7.3, h: 0.45, fontSize: 18, color: SOFT });
  txt(s, [
    { text: "Hrishikesh Milind Gawas", options: { bold: true } }, { text: "   2024122006", options: { fontFace: MONO, color: SOFT, breakLine: true } },
    { text: "Vedant Pahariya", options: { bold: true } }, { text: "   20231XXXXX", options: { fontFace: MONO, color: SOFT } },
  ], { x: 0.8, y: 5.05, w: 7.0, h: 0.85, fontSize: 16, paraSpaceAfter: 4 });
  // line drawing of the cell array with dimension arrows
  const X0 = 9.15, Y0 = 1.55, cw = 0.3;
  for (let r = 0; r < 8; r++) for (let c = 0; c < 9; c++)
    s.addShape(pres.shapes.RECTANGLE, { x: X0 + c * cw, y: Y0 + r * cw, w: cw - 0.06, h: cw - 0.06, fill: { type: "none" }, line: { color: (r === 5 && c === 6) ? AMBER : "8FB3D1", width: 0.75 }, objectName: "cell" });
  dimV(s, X0 - 0.2, Y0, Y0 + 8 * cw - 0.06, "128 ROWS");
  dimH(s, X0, X0 + 9 * cw - 0.06, Y0 + 8 * cw + 0.15, "64 COLUMNS");
  label(s, "FIG. 0  DP_CELL ARRAY, 1 KB MACRO", X0, Y0 + 8 * cw + 0.62, 3.5, SOFT, 9);
  s.addNotes("Good morning. We are Hrishikesh Gawas and Vedant Pahariya. We present the mid-evaluation of our AMCAS project. The project studies approximate SRAM for quantized transformer inference. We use one 8T SRAM array with two operating modes. A compiler flag selects the mode for each tensor. This talk shows the work in version 1 and the open items.");
}

// ================================================================== 2 problem
sec("Problem and plan");
{
  const s = slide();
  kicker(s, "The problem");
  s.addText("Low SRAM voltage saves energy and adds bit errors", { placeholder: "title" });
  txt(s, "SRAM supply sets most of the memory energy. INT8 and INT4 weights tolerate more bit errors than FP16. We use this tolerance.", { x: 0.65, y: 1.75, w: 11.8, h: 0.75, fontSize: 17, color: SOFT });
  [["MODE H  /  AS SPECIFIED", "1.8 V", ["Full speed", "Near-zero bit errors", "Critical data: scales, MSBs, sensitive tensors"], LINE],
   ["MODE L  /  LOW POWER", "0.85 to 1.0 V", ["Slower timing", "Some bit errors", "Tolerant data: LSBs, robust tensors"], AMBER]].forEach(([h, v, items, col], i) => {
    const x = 0.65 + i * 6.05;
    panel(s, x, 2.75, 5.75, 3.55, "mode panel");
    label(s, h, x + 0.3, 2.95, 5.2, col, 11);
    big(s, v, x + 0.3, 3.35, 5.2, col, 36);
    s.addText(items.map((t, k) => ({ text: t, options: { bullet: { indent: 16 }, breakLine: k < items.length - 1 } })), { x: x + 0.3, y: 4.35, w: 5.2, h: 1.7, fontFace: "Segoe UI", fontSize: 16, color: LINE, paraSpaceAfter: 8, margin: 0, valign: "top", isTextBox: true });
  });
  arrow(s, 6.45, 4.5, 6.65, 4.5, false, AMBER);
  s.addNotes("SRAM supply voltage controls most of the memory energy. A lower voltage saves energy. It also causes bit errors. Quantized INT8 and INT4 weights tolerate more bit errors than FP16 weights. We use this tolerance. Mode H keeps the full supply and gives almost zero errors. Mode L lowers the array supply and runs slower. Mode L saves energy and adds some errors. A compiler flag sends critical data to Mode H.");
}

// ================================================================== 3 status
{
  const s = slide();
  kicker(s, "Status at mid-eval");
  s.addText("Three deliverables and where each one stands", { placeholder: "title" });
  const curve = haveG4 ? ["COMPLETE", LINE, "DistilBERT and GPT-2 curves complete for INT8 and INT4."]
    : ["PARTIAL", AMBER, `DistilBERT INT8 and INT4 complete. GPT‑2 INT8 complete.${haveG4 ? "" : " GPT‑2 INT4 running."}`];
  const D = [["01", "Bitcell variant", "COMPLETE", LINE, "sky130 OpenRAM dp_cell (8T, 1RW + 1R). Monte Carlo at 10 supply values."],
             ["02", "Fault-injection framework", "COMPLETE", LINE, "GPU injector for FP16, INT8 and INT4 weights, driven by the SPICE fault model."],
             ["03", "Accuracy vs energy curve", curve[0], curve[1], curve[2]]];
  D.forEach(([no, h, st, col, b], i) => {
    const x = 0.65 + i * 4.05;
    panel(s, x, 1.85, 3.75, 3.9, "deliverable panel");
    big(s, no, x + 0.3, 2.05, 1.2, AMBER, 40);
    s.addText(st, { x: x + 2.05, y: 2.25, w: 1.4, h: 0.32, fontFace: MONO, fontSize: 10, bold: true, color: col, align: "center", valign: "middle", margin: 0, line: { color: col, width: 1 }, isTextBox: true, objectName: "status stamp" });
    txt(s, h, { x: x + 0.3, y: 3.1, w: 3.2, h: 0.75, fontSize: 19, bold: true });
    txt(s, b, { x: x + 0.3, y: 3.95, w: 3.2, h: 1.6, fontSize: 15, color: SOFT });
  });
  s.addNotes("The project has three deliverables. The first is the bitcell variant. We use the 8T dual-port cell from the sky130 OpenRAM library. We characterized it with Monte Carlo simulation. The second is the fault-injection framework. Version 1 works for FP16, INT8 and INT4 weights. The third is the accuracy-versus-energy curve. The DistilBERT curves are complete. The GPT-2 INT8 curve is complete. The GPT-2 INT4 run continues now.");
}

// ================================================================== 4 literature
{
  const s = slide();
  kicker(s, "From the literature");
  s.addText("We join three published methods into one flow", { placeholder: "title" });
  const L = [["CELL FAILURE PROBABILITY", "Mukhopadhyay et al., TCAD 2005\nChen et al., TVLSI 2009", "P(fail) per cell vs VDD"],
             ["FAULT MAP", "Chandramoorthy et al., HPCA 2019", "Nested maps, per-cell weakness"],
             ["INJECTION ON INTEGER CODES", "Stutz et al., TPAMI 2022\nGao et al., ISCAS 2024", "Flip stored INT codes, measure accuracy"]];
  L.forEach(([h, src, out], i) => {
    const x = 0.65 + i * 4.15;
    panel(s, x, 1.85, 3.6, 2.9, "method panel");
    label(s, `STAGE ${i + 1}`, x + 0.25, 2.0, 3.1, AMBER, 10);
    txt(s, h, { x: x + 0.25, y: 2.35, w: 3.1, h: 0.5, fontFace: THEME.headFontFace, fontSize: 17, bold: true });
    txt(s, src, { x: x + 0.25, y: 2.95, w: 3.1, h: 0.8, fontSize: 14, italic: true, color: SOFT });
    txt(s, out, { x: x + 0.25, y: 3.95, w: 3.1, h: 0.6, fontSize: 15 });
    if (i < 2) arrow(s, x + 3.65, 3.3, x + 4.1, 3.3, false, AMBER);
  });
  panel(s, 0.65, 5.1, 12.05, 1.1, "gap note", true);
  txt(s, [{ text: "GAP  ", options: { fontFace: MONO, bold: true, color: AMBER } }, { text: "No paper in our set of 58 joins an SRAM fault map, INT4/INT8 transformers and an energy curve." }],
    { x: 0.95, y: 5.1, w: 11.5, h: 1.1, fontSize: 17, valign: "middle" });
  s.addNotes("We collected 58 papers. We use the methods of five of them. Mukhopadhyay and Chen give the failure probability of one cell. Chandramoorthy turns that probability into a fault map. In that map, a faulty cell stays faulty at lower voltage. Stutz and Gao inject errors into the stored integer codes. No paper in our set joins these steps with an energy curve. Our framework joins them.");
}

// ================================================================== 5 macro (line drawing)
sec("Circuit model");
{
  const s = slide();
  kicker(s, "Memory under test");
  s.addText("sky130 OpenRAM macro, 1 KB, 1RW + 1R ports", { placeholder: "title" });
  const X = 1.75, Y = 2.05;
  s.addShape(pres.shapes.RECTANGLE, { x: X, y: Y, w: 1.3, h: 2.9, fill: { type: "none" }, line: { color: "8FB3D1", width: 1 }, objectName: "decoder" });
  txt(s, "ROW\nDECODER\n+ WL\nDRIVERS", { x: X, y: Y, w: 1.3, h: 2.9, fontFace: MONO, fontSize: 11, color: SOFT, align: "center", valign: "middle" });
  s.addShape(pres.shapes.RECTANGLE, { x: X + 1.45, y: Y, w: 3.9, h: 2.9, fill: { type: "none" }, line: { color: "8FB3D1", width: 1 }, objectName: "array" });
  for (let r = 0; r < 7; r++) for (let c = 0; c < 10; c++)
    s.addShape(pres.shapes.RECTANGLE, { x: X + 1.62 + c * 0.37, y: Y + 0.17 + r * 0.38, w: 0.27, h: 0.27, fill: { type: "none" }, line: { color: (r === 3 && c === 7) ? AMBER : "4F7699", width: 0.75 }, objectName: "cell" });
  s.addShape(pres.shapes.RECTANGLE, { x: X + 1.45, y: Y + 3.05, w: 3.9, h: 0.95, fill: { type: "none" }, line: { color: "8FB3D1", width: 1 }, objectName: "periphery" });
  txt(s, "PRECHARGE  /  2:1 MUX\n32 SENSE AMPS  /  WRITE DRIVERS", { x: X + 1.45, y: Y + 3.05, w: 3.9, h: 0.95, fontFace: MONO, fontSize: 11, color: SOFT, align: "center", valign: "middle" });
  dimV(s, X - 0.2, Y, Y + 2.9, "128 ROWS");
  dimH(s, X + 1.45, X + 5.35, Y - 0.25, "");
  s.addText("64 COLUMNS", { x: X + 1.45, y: Y - 0.55, w: 3.9, h: 0.25, fontFace: MONO, fontSize: 10, color: AMBER, align: "center", margin: 0, isTextBox: true });
  label(s, "FIG. 1  SKY130_SRAM_1KBYTE_1RW1R_32X256_8", X - 0.95, Y + 4.2, 6.5, SOFT, 9);
  [["256 x 32 bit", "words x width"], ["4 / 8", "INT8 / INT4 weights per word"], ["9.6 pJ", "read energy per word at 1.8 V (OpenRAM .lib)"]].forEach(([a, b], i) => {
    big(s, a, 8.1, 1.85 + i * 1.05, 4.6, AMBER, 28);
    txt(s, b, { x: 8.1, y: 2.45 + i * 1.05, w: 4.6, h: 0.35, fontSize: 14, color: SOFT });
  });
  panel(s, 8.1, 5.15, 4.6, 1.2, "caveat", true);
  txt(s, "Limit: both ports touch the storage nodes. A read disturbs the cell like a 6T read.", { x: 8.3, y: 5.15, w: 4.2, h: 1.2, fontSize: 14, valign: "middle" });
  s.addNotes("We use the macro sky130_sram_1kbyte_1rw1r_32x256_8 from OpenRAM. It stores 256 words of 32 bits. One word holds four INT8 weights or eight INT4 weights. The array has 128 rows and 64 columns. The macro includes decoders, precharge, sense amplifiers and write drivers. The cell is a dual-port 8T cell. Both ports connect to the storage nodes. Thus a read disturbs the cell like a 6T read. We state this limit in the report.");
}

// ================================================================== 6 simulation
{
  const s = slide();
  kicker(s, "Simulation setup");
  s.addText("Fast Monte Carlo with flattened model cards", { placeholder: "title" });
  ["SCHEMATIC\nNETLIST", "FLATTENED\nMODEL CARDS", "dVth PER\nTRANSISTOR", "250 COLUMNS\nPER NETLIST", "NGSPICE\n16 JOBS"].forEach((t, i) => {
    const x = 0.65 + i * 2.48;
    s.addShape(pres.shapes.RECTANGLE, { x, y: 1.9, w: 2.0, h: 1.15, fill: { color: PANEL, transparency: 25 }, line: { color: i === 2 ? AMBER : "8FB3D1", width: i === 2 ? 1.5 : 0.75 }, objectName: "flow step" });
    txt(s, t, { x, y: 1.9, w: 2.0, h: 1.15, fontFace: MONO, fontSize: 13, bold: true, color: i === 2 ? AMBER : LINE, align: "center", valign: "middle" });
    if (i < 4) arrow(s, x + 2.03, 2.47, x + 2.45, 2.47, false, AMBER);
  });
  [["5.6 GB > 0.3 GB", "ngspice memory after flattening"], ["29.8 / 38.4 mV", "sigma Vth, NMOS / PMOS (PDK slopes)"], ["1000 cells", "per VDD, 10 VDD values, TT, 27 C"]].forEach(([a, b], i) => {
    const x = 0.65 + i * 4.1;
    big(s, a, x, 3.65, 3.9, AMBER, 28);
    txt(s, b, { x, y: 4.35, w: 3.9, h: 0.4, fontSize: 14, color: SOFT });
  });
  txt(s, "Flattening removes per-device mismatch. We add it back as an instance threshold shift (delvto).", { x: 0.65, y: 5.3, w: 8.3, h: 0.8, fontSize: 15, italic: true, color: SOFT });
  s.addNotes("A full macro transient did not converge in ngspice. Thus we simulate columns. Each netlist holds 250 independent columns with one test cell each. We use the schematic netlist and flattened model cards. Flattening cut memory from 5.6 GB to 0.3 GB. Flattening also removes per-device mismatch. We add mismatch back as a threshold shift on every transistor. The PDK mismatch slopes give a sigma of 29.8 mV for NMOS and 38.4 mV for PMOS. We simulate 1000 cells at each of ten supply values.");
}

// ================================================================== 7 failure checks
{
  const s = slide();
  kicker(s, "What we measure");
  s.addText("Four failure checks for every simulated cell", { placeholder: "title" });
  [["WRITE FAILURE", "The cell does not flip within the write pulse (3x nominal write time)."],
   ["SENSE FAILURE", "Bitline difference at sense time is smaller than the sense amp offset (sigma 18 mV)."],
   ["READ DISTURB", "The stored value flips during a read on port 1."],
   ["HOLD FAILURE", "The cell loses data while idle at the mode supply."]].forEach(([h, b], i) => {
    const x = 0.65 + (i % 2) * 6.05, y = 1.85 + Math.floor(i / 2) * 1.95;
    panel(s, x, y, 5.75, 1.7, "check panel");
    label(s, `F${i + 1}  ${h}`, x + 0.3, y + 0.25, 5.2, AMBER, 12);
    txt(s, b, { x: x + 0.3, y: y + 0.7, w: 5.2, h: 0.9, fontSize: 15 });
  });
  txt(s, "Each failure gives a stuck-at bit. The stuck value depends on the stored data.", { x: 0.65, y: 5.85, w: 8.3, h: 0.4, fontSize: 15, italic: true, color: SOFT });
  s.addNotes("We check four failure types for each cell. A write failure means the cell does not flip within the write pulse. A sense failure means the bitline difference is smaller than the sense amplifier offset. A read disturb means the stored value flips during a read. A hold failure means the cell loses data while idle. Each failure gives a stuck-at bit. The stuck value depends on the stored data.");
}

// ================================================================== 8 BER chart
{
  const s = slide();
  kicker(s, "Fault model result");
  s.addText("Bit error rate rises fast below 1.0 V", { placeholder: "title" });
  const cl = (x) => Math.max(x, 1e-12), labels = VS.map((v) => v.toFixed(2));
  s.addChart(pres.charts.LINE, [
    { name: "Effective BER", labels, values: VS.map((v) => cl(pm(v).BER_eff)) },
    { name: "Write failure", labels, values: VS.map((v) => cl(0.5 * (pm(v).pw1 + pm(v).pw0))) },
    { name: "Sense failure", labels, values: VS.map((v) => cl(0.5 * (pm(v).p_sense1 + pm(v).p_sense0))) },
  ], Object.assign(axis(), {
    x: 0.65, y: 1.75, w: 8.1, h: 4.65, valAxisLogScaleBase: 10, valAxisMinVal: 1e-12, valAxisMaxVal: 1, valAxisLabelFormatCode: "0E+0",
    chartColors: [AMBER, LINE, CYAN], lineSize: 2.25, lineDataSymbol: "circle", lineDataSymbolSize: 7,
    showLegend: true, legendPos: "b", showCatAxisTitle: true, catAxisTitle: "Array VDD (V)", showValAxisTitle: true, valAxisTitle: "Probability per bit", objectName: "BER vs VDD chart",
  }));
  [[1.0, "at 1.0 V"], [0.9, "at 0.9 V"], [0.85, "at 0.85 V"]].forEach(([v, l], i) => {
    big(s, sci(pm(v).BER_eff), 9.2, 1.85 + i * 1.2, 3.5, i ? AMBER : LINE, 30);
    txt(s, "effective BER " + l, { x: 9.2, y: 2.5 + i * 1.2, w: 3.5, h: 0.35, fontSize: 14, color: SOFT });
  });
  txt(s, "Write failure dominates at low VDD. Read disturb stays near zero. Values below 1e-12 sit on the floor.", { x: 9.2, y: 5.4, w: 3.5, h: 1.0, fontSize: 12, italic: true, color: SOFT });
  s.addNotes("This chart shows the effective bit error rate against the array supply. Errors stay at or below one in a billion down to 1.2 V. At 1.0 V the rate is 3.5 in ten million. At 0.9 V the rate rises to almost one in a thousand. Write failure is the main cause at low voltage. Read disturb stays near zero for this cell. We fit Gaussian tails to extend the 1000-sample data.");
}

// ================================================================== 9 energy
{
  const s = slide();
  kicker(s, "Energy and speed");
  s.addText("Mode L reads cost less energy and take more time", { placeholder: "title" });
  const labels = VS.map((v) => v.toFixed(2));
  s.addChart(pres.charts.BAR, [{ name: "Read energy per 32-bit word (pJ)", labels, values: VS.map((v) => Number(pm(v).E_read_word_pJ.toFixed(2))) }],
    Object.assign(axis(), {
      x: 0.65, y: 1.75, w: 7.7, h: 4.65, barDir: "col", chartColors: [CYAN], showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 10, dataLabelColor: LINE, dataLabelFontFace: "+mn-lt", dataLabelFormatCode: "0.0",
      showLegend: false, showTitle: true, title: "Read energy per 32-bit word (pJ)", showCatAxisTitle: true, catAxisTitle: "Array VDD (V)", valAxisMinVal: 0, barGapWidthPct: 45, objectName: "energy chart",
    }));
  big(s, Math.round(100 * pm(1.0).E_read_word_pJ / pm(1.8).E_read_word_pJ) + " %", 8.85, 1.85, 3.9, AMBER, 44);
  txt(s, "of the 1.8 V read energy at 1.0 V", { x: 8.85, y: 2.7, w: 3.9, h: 0.4, fontSize: 14, color: SOFT });
  big(s, `${pm(1.8).t_sense_ns.toFixed(1)} > ${pm(1.0).t_sense_ns.toFixed(1)} ns`, 8.85, 3.45, 3.9, LINE, 34);
  txt(s, "sense time, 1.8 V to 1.0 V", { x: 8.85, y: 4.2, w: 3.9, h: 0.4, fontSize: 14, color: SOFT });
  txt(s, "Energy model: bitline charge x 64 columns + periphery from the OpenRAM .lib, scaled by VDD squared.", { x: 8.85, y: 5.0, w: 3.9, h: 1.0, fontSize: 12, italic: true, color: SOFT });
  s.addNotes("This chart shows the read energy for one 32-bit word. At 1.8 V one read uses about 9.6 pJ. At 1.0 V one read uses 3.6 pJ. That is 38 percent of the full-supply energy. The low supply also slows the cell. Sense time grows from 0.2 ns at 1.8 V to 1.4 ns at 1.0 V. Thus Mode L is the low-power and low-speed mode.");
}

// ================================================================== 10 framework
sec("Framework and results");
{
  const s = slide();
  kicker(s, "Fault-injection framework");
  s.addText("From the fault model to transformer weights", { placeholder: "title" });
  [["QUANTIZE", "INT8 per row\nINT4 group 128"], ["PACK", "32-bit words\nmacro order"], ["LOCATE", "row, column,\nsense amp"], ["SAMPLE", "stuck-at masks\non GPU"], ["RUN", "dequantize,\nevaluate"]].forEach(([h, b], i) => {
    const x = 0.65 + i * 2.48;
    s.addShape(pres.shapes.OVAL, { x: x + 0.6, y: 1.9, w: 0.8, h: 0.8, fill: { type: "none" }, line: { color: i === 3 ? AMBER : "8FB3D1", width: 1.25 }, objectName: "step" });
    txt(s, String(i + 1), { x: x + 0.6, y: 1.9, w: 0.8, h: 0.8, fontFace: MONO, fontSize: 18, bold: true, color: i === 3 ? AMBER : LINE, align: "center", valign: "middle" });
    txt(s, h, { x, y: 2.9, w: 2.0, h: 0.35, fontFace: MONO, fontSize: 13, bold: true, color: AMBER, align: "center" });
    txt(s, b, { x, y: 3.3, w: 2.0, h: 0.8, fontSize: 14, color: SOFT, align: "center" });
    if (i < 4) arrow(s, x + 1.5, 2.3, x + 3.03, 2.3, false, DIM);
  });
  [["COLUMN FAULTS", "One sense amp offset applies to all cells of its column."], ["NESTED MAPS", "The same random draws apply at every VDD. A faulty cell stays faulty at lower VDD."]].forEach(([h, b], i) => {
    const x = 0.65 + i * 6.05;
    panel(s, x, 4.6, 5.75, 1.45, "note panel");
    label(s, h, x + 0.3, 4.8, 5.2, AMBER, 12);
    txt(s, b, { x: x + 0.3, y: 5.2, w: 5.2, h: 0.75, fontSize: 15 });
  });
  s.addNotes("This slide shows how faults reach the model. We quantize each weight matrix to INT8 or INT4 codes. We pack the codes into 32-bit words in macro order. Each bit then has a row, a column and a sense amplifier. The sampler gives each bit a stuck-at value or no fault. One sense amplifier offset applies to a full column. This gives column faults, as measured chips show. The same random draws apply at every voltage. Thus a faulty cell stays faulty at lower voltage.");
}

// ================================================================== 11 uniform check
{
  const s = slide();
  kicker(s, "Check against literature");
  s.addText("DistilBERT with random bit flips", { placeholder: "title" });
  const bers = [1e-6, 1e-5, 1e-4, 1e-3], labels = ["1e-6", "1e-5", "1e-4", "1e-3"];
  s.addChart(pres.charts.LINE, ["fp16", "int8", "int4"].map((f) => ({ name: f.toUpperCase(), labels, values: bers.map((b) => { const v = uni(DB, f, b, mean); return v === null ? 0 : Number((100 * v).toFixed(1)); }) })),
    Object.assign(axis(), {
      x: 0.65, y: 1.75, w: 7.7, h: 4.65, chartColors: [RED, AMBER, CYAN], lineSize: 2.25, lineDataSymbol: "circle", lineDataSymbolSize: 7, valAxisMinVal: 0, valAxisMaxVal: 100,
      showLegend: true, legendPos: "b", showCatAxisTitle: true, catAxisTitle: "Bit error rate (uniform, per bit)", showValAxisTitle: true, valAxisTitle: "Accuracy (%)",
      showTitle: true, title: "Emotion classification, 6 classes, 1000 test samples", objectName: "uniform BER chart",
    }));
  s.addText([`Clean: FP16 ${pct(clean(DB, "fp16"))}, INT8 ${pct(clean(DB, "int8"))}`, "FP16 fails at 1e-7: exponent flips make huge weights", `INT8 holds to 1e-3, falls to ${pct(uni(DB, "int8", 1e-2, mean))} at 1e-2`].map((t, i, a) => ({ text: t, options: { bullet: { indent: 16 }, breakLine: i < a.length - 1 } })),
    { x: 8.85, y: 1.9, w: 3.9, h: 2.6, fontFace: "Segoe UI", fontSize: 15, color: LINE, paraSpaceAfter: 9, margin: 0, valign: "top", isTextBox: true });
  panel(s, 8.85, 4.75, 3.9, 1.6, "open question", true);
  txt(s, "[CHECK] Gao et al. report INT8 holds to 1e-2. They may count errors per weight: 8x fewer per bit.", { x: 9.05, y: 4.75, w: 3.5, h: 1.6, fontSize: 13, valign: "middle" });
  s.addNotes("First we check the framework against published results. We flip random bits at a fixed rate in DistilBERT. The task is six-class emotion classification. FP16 weights fail at a rate of one in ten million. A flip in the exponent makes a very large weight. INT8 weights keep full accuracy up to one in a thousand. INT4 weights behave like INT8 weights in this range. Gao and others report that INT8 holds up to one in a hundred. We think that they count one error per weight. That count gives a per-bit rate eight times lower. We will check this in version 2.");
}

// ================================================================== 12 DistilBERT accuracy vs energy
{
  const s = slide();
  kicker(s, "Accuracy vs energy");
  s.addText("DistilBERT keeps accuracy down to 0.9 V", { placeholder: "title" });
  const labels = POLV.map((v) => v.toFixed(2));
  const SER = [["int8", "allL", "INT8, all bits in Mode L"], ["int8", "msb1H", "INT8, MSB in Mode H"], ["int4", "allL", "INT4, all bits in Mode L"]];
  s.addChart(pres.charts.LINE, SER.map(([f, k, nm]) => ({ name: nm, labels, values: POLV.map((v) => { const x = sv(DB, f, k, v, mean); return x === null ? 0 : Number((100 * x).toFixed(1)); }) })),
    Object.assign(axis(), {
      x: 0.65, y: 1.75, w: 7.7, h: 4.65, chartColors: [LINE, AMBER, CYAN], lineSize: 2.25, lineDataSymbol: "circle", lineDataSymbolSize: 7, valAxisMinVal: 0, valAxisMaxVal: 100,
      showLegend: true, legendPos: "b", showCatAxisTitle: true, catAxisTitle: "Mode L array VDD (V)", showValAxisTitle: true, valAxisTitle: "Accuracy (%)", objectName: "policy chart",
    }));
  [[sv(DB, "int8", "allL", 1.0, mean), relE(DB, "int8", "allL", 1.0), "INT8, all bits in Mode L at 1.0 V", LINE],
   [sv(DB, "int4", "allL", 0.9, mean), relE(DB, "int4", "allL", 0.9), "INT4, all bits in Mode L at 0.9 V", AMBER]].forEach(([acc, e, l, col], i) => {
    const y = 1.85 + i * 2.0;
    panel(s, 8.85, y, 3.9, 1.75, "callout");
    big(s, pct(acc), 9.1, y + 0.12, 3.5, col, 32);
    txt(s, `at ${ex(e)} read energy`, { x: 9.1, y: y + 0.85, w: 3.5, h: 0.35, fontSize: 15, bold: true });
    txt(s, l, { x: 9.1, y: y + 1.2, w: 3.5, h: 0.35, fontSize: 13, color: SOFT });
  });
  txt(s, `Clean: INT8 ${pct(clean(DB, "int8"))}, INT4 ${pct(clean(DB, "int4"))}. Energy is relative to INT8 at 1.8 V.`, { x: 8.85, y: 5.85, w: 3.9, h: 0.6, fontSize: 12, italic: true, color: SOFT });
  s.addNotes("Now we use our SRAM fault model in place of random flips. The chart shows accuracy against the Mode L supply. With all bits in Mode L, INT8 accuracy holds down to 0.9 V. At 1.0 V INT8 keeps 92.3 percent at 38 percent of the read energy. At 0.85 V the INT8 accuracy falls to 53 percent. Keeping only the top bit in Mode H holds 92.4 percent at 0.85 V. INT4 stores half the bits of INT8. At 0.9 V INT4 keeps 92.8 percent at 22 percent of the INT8 read energy.");
}

// ================================================================== 13 GPT-2
{
  const s = slide();
  kicker(s, "GPT-2 results");
  s.addText("GPT-2 is more sensitive than DistilBERT", { placeholder: "title" });
  if (haveG8) {
    const R = [["Clean INT8", "1.8 V", "1.00x", ppl(clean(G2, "int8"))],
      ["All bits in Mode L", "1.0 V", ex(relE(G2, "int8", "allL", 1.0)), ppl(sv(G2, "int8", "allL", 1.0, median))],
      ["All bits in Mode L", "0.9 V", ex(relE(G2, "int8", "allL", 0.9)), ppl(sv(G2, "int8", "allL", 0.9, median))],
      ["Upper 4 bits in Mode H", "0.9 V", ex(relE(G2, "int8", "msbH", 0.9)), ppl(sv(G2, "int8", "msbH", 0.9, median))],
      ["Upper 4 bits in Mode H", "0.85 V", ex(relE(G2, "int8", "msbH", 0.85)), ppl(sv(G2, "int8", "msbH", 0.85, median))],
      ["Embeddings in Mode H", "0.9 V", ex(relE(G2, "int8", "embH", 0.9)), ppl(sv(G2, "int8", "embH", 0.9, median))]];
    label(s, "TABLE 1  GPT-2 INT8, WIKITEXT-2 PERPLEXITY (MEDIAN OF 3 MAPS)", 0.65, 1.8, 7.8, SOFT, 10);
    s.addTable([hdr(["POLICY", "MODE L VDD", "READ ENERGY", "PERPLEXITY"]), ...R.map((r, i) => r.map((c, j) => ({ text: c, options: j === 3 && (i === 1 || i === 3) ? { bold: true, color: AMBER } : {} })))],
      tableOpts(0.65, 2.15, 7.7, [3.0, 1.5, 1.5, 1.7]));
  } else {
    pending(s, 0.65, 1.85, 7.7, 3.9, "[PENDING]\nGPT-2 INT8 perplexity vs VDD");
  }
  if (haveG4) {
    panel(s, 8.85, 1.85, 3.9, 1.7, "int4 panel");
    label(s, "GPT-2 INT4, ALL BITS IN MODE L", 9.05, 2.0, 3.6, AMBER, 10);
    txt(s, [1.0, 0.9].map((v) => `${v.toFixed(1)} V:  ${ppl(sv(G2, "int4", "allL", v, median))}  (${ex(relE(G2, "int4", "allL", v))})`).join("\n") + `\nclean: ${ppl(clean(G2, "int4"))}`, { x: 9.05, y: 2.4, w: 3.6, h: 1.1, fontFace: MONO, fontSize: 13 });
  } else {
    pending(s, 8.85, 1.85, 3.9, 1.7, "[PENDING]\nGPT-2 INT4 perplexity vs VDD\n(run in progress)");
  }
  panel(s, 8.85, 3.8, 3.9, 2.55, "finding");
  label(s, "FINDINGS", 9.05, 3.95, 3.5, AMBER, 11);
  txt(s, "Bits 5 to 7 break GPT-2 at BER 1e-3. INT4 embeddings raise perplexity from 33 to 1314, so embeddings stay INT8.", { x: 9.05, y: 4.35, w: 3.5, h: 1.9, fontSize: 14 });
  s.addNotes("GPT-2 is more sensitive than DistilBERT. With all bits in Mode L, GPT-2 is safe only down to 1.0 V. At 1.0 V the perplexity stays at 32.1 with 38 percent of the read energy. At 0.9 V the model fails. Keeping the upper four bits in Mode H fixes this. Then the perplexity is 32.4 with 66 percent of the energy. The bit-position test explains the result. Flips in bits 5 to 7 break GPT-2 at a rate of one in a thousand. GPT-2 in INT4 keeps a perplexity of 35.3 at 1.0 V. It uses 25 percent of the INT8 read energy. INT4 embeddings raise perplexity from 33 to 1314. Thus we keep embeddings at INT8.");
}

// ================================================================== 14 limits
sec("Next steps");
{
  const s = slide();
  kicker(s, "Limits of version 1");
  s.addText("What version 1 does not cover yet", { placeholder: "title" });
  [["CORNERS", "TT corner at 27 C only"], ["TAILS", "Gaussian fits, no importance sampling"], ["SENSE AMP", "Offset estimated (18 mV), not simulated"],
   ["WRITE TEST", "Reads the slow node. Overstates failures when writing a 1"], ["ENERGY", "Bitline charge + OpenRAM .lib estimate"], ["SCOPE", "Weights only; scales and LayerNorm error-free"]].forEach(([h, b], i) => {
    const x = 0.65 + (i % 3) * 4.05, y = 1.95 + Math.floor(i / 3) * 1.95;
    panel(s, x, y, 3.75, 1.65, "limit panel");
    label(s, h, x + 0.25, y + 0.22, 3.2, AMBER, 12);
    txt(s, b, { x: x + 0.25, y: y + 0.65, w: 3.25, h: 0.9, fontSize: 15 });
  });
  s.addText("OPEN ITEMS", { x: 0.75, y: 5.95, w: 2.4, h: 0.5, fontFace: MONO, fontSize: 18, bold: true, color: RED, align: "center", valign: "middle", line: { color: RED, width: 2 }, rotate: -6, margin: 0, isTextBox: true, objectName: "stamp" });
  s.addNotes("Version 1 has clear limits. We simulate only the typical corner at 27 degrees. We extend the tails with Gaussian fits. Importance sampling comes in version 2. We estimate the sense amplifier offset as 18 mV from device sizes. We do not simulate the sense amplifier yet. The write test reads the slow node. Thus it overstates write failures for stored ones. The energy model uses bitline charge and the OpenRAM liberty file. We keep scales and LayerNorm data free of errors.");
}

// ================================================================== 15 plan
{
  const s = slide();
  kicker(s, "Plan for the final version");
  s.addText("Version 2 tasks", { placeholder: "title" });
  label(s, "TABLE 2  WORK PLAN", 0.65, 1.8, 6, SOFT, 10);
  const T = [["01", "Importance sampling and a simulated sense amp"], ["02", "SS and FF corners, 85 C"], ["03", "Per-tensor criticality flag from sensitivity data"],
             ["04", "Llama-3.2-1B and Qwen models in INT4"], ["05", "Energy cross-check with CACTI and NVSim"], ["06", "Faults in the KV cache"]];
  s.addTable([hdr(["NO.", "TASK", "OWNER", "TARGET DATE"]), ...T.map(([a, b]) => [{ text: a, options: { fontFace: MONO, color: AMBER, bold: true } }, b, { text: "[Owner]", options: { fontFace: MONO, color: SOFT } }, { text: "[Target date]", options: { fontFace: MONO, color: SOFT } }])],
    Object.assign(tableOpts(0.65, 2.15, 8.3, [0.7, 4.6, 1.3, 1.7]), { fontSize: 14 }));
  big(s, "Questions?", 9.4, 4.9, 3.3, AMBER, 36);
  s.addNotes("For the final version we plan six tasks. First, we add importance sampling and a simulated sense amplifier. Second, we add the slow and fast corners and 85 degrees. Third, we build a per-tensor criticality flag from sensitivity data. Fourth, we test Llama-3.2-1B and Qwen models in INT4. Fifth, we cross-check the energy with CACTI and NVSim. Sixth, we add faults in the KV cache. Thank you. We welcome your questions.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT, "slides:", n, "| db int4:", haveDB4, "| gpt2 int8:", haveG8, "| gpt2 int4:", haveG4);
})();
