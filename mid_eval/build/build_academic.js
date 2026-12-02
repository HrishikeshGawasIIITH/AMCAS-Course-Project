// Mid-evaluation deck in the style of DRIE_Bosch_Cryo_Topic20.pptx (academic seminar look).
// Run: node build_academic.js   (reads ../../v1 results)
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require("./apply_theme.js");

const V1 = path.join(__dirname, "..", "..", "v1");
const FIG = path.join(__dirname, "fig");
const OUT = path.join(__dirname, "..", "AMCAS_MidEval_v1.pptx");

// ------------------------------------------------------------------ data
const P = JSON.parse(fs.readFileSync(path.join(V1, "fault_params.json"))).modes;
const VS = Object.keys(P).map(Number).sort((a, b) => a - b);
const pm = (v) => P[Object.keys(P).find((k) => Math.abs(Number(k) - v) < 1e-6)];
function rows(model) {
  const f = path.join(V1, "results", model + ".jsonl");
  return fs.existsSync(f) ? fs.readFileSync(f, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l)) : [];
}
const mean = (a) => (a.length ? a.reduce((s, x) => s + x, 0) / a.length : null);
const median = (a) => { if (!a.length) return null; const b = [...a].sort((x, y) => x - y); return b[Math.floor(b.length / 2)]; };
const pick = (R, f) => R.filter(f).map((r) => r.value);
const DB = rows("distilbert"), G2 = rows("gpt2");
const clean = (R, fmt) => mean(pick(R, (r) => r.exp === "clean" && r.fmt === fmt));
const uni = (R, fmt, ber) => mean(pick(R, (r) => r.exp === "uniform" && r.fmt === fmt && Math.abs(r.ber / ber - 1) < 1e-6));
const sv = (R, fmt, pol, V, st) => st(pick(R, (r) => r.exp === "sram" && r.fmt === fmt && r.policy === pol && Math.abs(r.V - V) < 1e-6));
const relE = (R, fmt, pol, V) => {
  const r = R.find((x) => x.exp === "sram" && x.fmt === fmt && x.policy === pol && Math.abs(x.V - V) < 1e-6);
  const r8 = R.find((x) => x.exp === "sram" && x.fmt === "int8");
  if (!r || !r8) return null;
  const eH = pm(1.8).E_read_bit_pJ, eL = pm(V).E_read_bit_pJ;
  return (r.total_bits * (r.frac_H * eH + (1 - r.frac_H) * eL)) / (r8.total_bits * eH);
};
const POLV = [1.1, 1.0, 0.9, 0.85, 0.8];
const pct = (x) => (x === null ? "n/a" : (100 * x).toFixed(1) + " %");
const ppl = (x) => (x === null ? "n/a" : x > 1e4 ? "fails (> 10⁴)" : x.toFixed(1));
const ex = (x) => (x === null ? "n/a" : x.toFixed(2) + "×");
const sci = (x) => { if (!x) return "0"; const e = Math.floor(Math.log10(x)); return `${(x / 10 ** e).toFixed(1)}×10${sup(e)}`; };
function sup(e) { const m = { "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" }; return String(e).split("").map((c) => m[c]).join(""); }

// ------------------------------------------------------------------ style (matched to the reference deck)
const MAROON = "12352F", ORANGE = "E2582D", TEAL = "2F8F83", MUSTARD = "D9A93A", VIOLET = "6B5B95", TXT = "262626", BODY2 = "404040", CAP = "595959", FOOT = "8C8C8C", SI = "BFBFBF", DARK = "4D4D4D", HEADF = "E6EFEC";
const THEME = {
  name: "AMCAS Seminar", headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: "000000", lt1: "FFFFFF", dk2: MAROON, lt2: HEADF, accent1: MAROON, accent2: ORANGE, accent3: TEAL, accent4: MUSTARD, accent5: VIOLET, accent6: DARK, hlink: MAROON, folHlink: ORANGE },
};
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: "Calibri", bodyFontFace: "Calibri" };
pres.title = "Precision-Scalable SRAM for Quantized Transformer Inference";
pres.author = "Hrishikesh Milind Gawas, Vedant Pahariya";

const FOOTER = "Advanced Memory Circuits and Systems  |  Mid-evaluation: precision-scalable SRAM";
pres.defineSlideMaster({
  title: "ACAD_TITLE", background: { color: "FFFFFF" },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.0, w: 6.9, h: 2.1, fontFace: "Calibri", fontSize: 38, color: MAROON, valign: "top", align: "left", margin: 0 }, text: "" } }],
});
pres.defineSlideMaster({
  title: "ACAD", background: { color: "FFFFFF" }, margin: [0.4, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85, fontFace: "Calibri", fontSize: 30, color: MAROON, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: FOOTER, options: { x: 0.6, y: 7.05, w: 8, h: 0.28, fontFace: "Calibri", fontSize: 9, color: FOOT, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.05, w: 0.5, h: 0.28, fontFace: "Calibri", fontSize: 9, color: FOOT, align: "right" },
});

// ------------------------------------------------------------------ helpers
let n = 0, cur = "";
const sec = (t) => { cur = t; pres.addSection({ title: t }); };
const slide = (m) => { n++; return pres.addSlide({ masterName: m || "ACAD", sectionTitle: cur }); };
function txt(s, text, o) { s.addText(text, Object.assign({ isTextBox: true, margin: 0, fontFace: "Calibri", fontSize: 16, color: TXT, valign: "top" }, o)); }
function head(s, text, x, y, w) { txt(s, text, { x, y, w, h: 0.35, fontSize: 17, bold: true }); }
function cap(s, text, x, y, w, h) { txt(s, text, { x, y, w, h: h || 0.5, fontSize: 11, color: CAP }); }
function bullets(s, items, x, y, w, h, size) {
  s.addText(items.map((t, i) => ({ text: t, options: { bullet: { indent: 18 }, breakLine: i < items.length - 1 } })),
    { x, y, w, h, fontFace: "Calibri", fontSize: size || 16, color: TXT, paraSpaceAfter: 8, margin: 0, valign: "top", isTextBox: true });
}
function table(s, data, x, y, w, colW, size) {
  const hdr = data[0].map((c) => ({ text: c, options: { bold: true, fill: { color: HEADF } } }));
  const body = data.slice(1).map((r) => r.map((c, j) => (typeof c === "object" ? c : { text: c, options: j === 0 ? { bold: true } : {} })));
  s.addTable([hdr, ...body], { x, y, w, colW, fontFace: "Calibri", fontSize: size || 13, color: TXT, border: { type: "solid", pt: 0.75, color: SI }, margin: [3, 6, 3, 6], valign: "middle", objectName: "table" });
}
function box(s, text, x, y, w, h, sub) {
  s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: "FFFFFF" }, line: { color: TEAL, width: 1 }, objectName: "flow box" });
  txt(s, sub ? [{ text, options: { breakLine: true } }, { text: sub, options: { fontSize: 11, color: CAP } }] : text, { x, y, w, h, fontSize: 14, align: "center", valign: "middle" });
}
function arrow(s, x1, y1, x2, y2) { s.addShape(pres.shapes.LINE, { x: x1, y: y1, w: x2 - x1, h: y2 - y1, line: { color: "7F7F7F", width: 1, endArrowType: "triangle" }, objectName: "arrow" }); }
const chartBase = () => ({
  catAxisLabelColor: CAP, valAxisLabelColor: CAP, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 11, valAxisLabelFontSize: 11,
  valGridLine: { color: "E3E3E3", size: 0.75 }, catGridLine: { style: "none" }, catAxisLineColor: SI, valAxisLineColor: SI,
  legendFontFace: "+mn-lt", legendFontSize: 11, legendColor: BODY2,
  catAxisTitleFontFace: "+mn-lt", valAxisTitleFontFace: "+mn-lt", catAxisTitleColor: CAP, valAxisTitleColor: CAP, catAxisTitleFontSize: 12, valAxisTitleFontSize: 12,
});

// ================================================================== 1 title
sec("Introduction");
{
  const s = slide("ACAD_TITLE");
  s.addText("Precision-Scalable SRAM for Quantized Transformer Inference", { placeholder: "title" });
  txt(s, "Mid-evaluation: fault model and accuracy-energy study (v1)", { x: 0.6, y: 3.25, w: 6.9, h: 0.75, fontSize: 20, color: CAP });
  txt(s, [
    { text: "Hrishikesh Milind Gawas  (2024122006)", options: { bold: true, breakLine: true } },
    { text: "Vedant Pahariya  (20231XXXXX)", options: { bold: true, breakLine: true } },
    { text: "ECE2.414 Advanced Memory Circuits and Systems", options: { breakLine: true } },
    { text: "IIIT Hyderabad  |  13 November 2026" },
  ], { x: 0.6, y: 4.45, w: 6.9, h: 1.5, fontSize: 14, color: TXT, paraSpaceAfter: 3 });
  s.addImage({ path: path.join(FIG, "dp_cell.png"), x: 7.75, y: 1.3, w: 4.95, h: 4.95 * 849 / 1227, altText: "Transistor-level schematic of the 8T dual-port dp_cell" });
  cap(s, "8T dual-port cell (dp_cell) of the sky130 OpenRAM macro [1]. Port 1 (red) is the read port.", 7.75, 4.85, 4.95);
  s.addNotes("Good morning. We are Hrishikesh Gawas and Vedant Pahariya. We present the mid-evaluation of our AMCAS project. The project studies approximate SRAM for quantized transformer inference. We use one 8T SRAM array with two operating modes. A compiler flag selects the mode for each tensor. This talk shows the work in version 1 and the open items.");
}

// ================================================================== 2 why two modes
{
  const s = slide();
  s.addText("Why two SRAM modes?", { placeholder: "title" });
  // (a) one INT8 weight
  const X = 0.6, Y = 1.75, bw = 0.7;
  for (let k = 0; k < 8; k++) {
    const hi = k < 4;
    s.addShape(pres.shapes.RECTANGLE, { x: X + k * bw, y: Y + 0.45, w: bw, h: 0.6, fill: { color: hi ? MAROON : MUSTARD }, line: { color: "FFFFFF", width: 1 }, objectName: "bit" });
    txt(s, "b" + (7 - k), { x: X + k * bw, y: Y + 0.45, w: bw, h: 0.6, fontSize: 13, color: hi ? "FFFFFF" : TXT, align: "center", valign: "middle" });
  }
  txt(s, "Mode H (1.8 V)", { x: X, y: Y, w: 4 * bw, h: 0.35, fontSize: 13, color: MAROON, align: "center" });
  txt(s, "Mode L (0.9 V)", { x: X + 4 * bw, y: Y, w: 4 * bw, h: 0.35, fontSize: 13, color: "A07818", align: "center" });
  cap(s, "(a) One INT8 weight. A flag can keep the high bits in Mode H and the low bits in Mode L.", X, Y + 1.15, 5.6);
  // (b) 32-bit word
  const Y2 = 3.65, ww = 1.4;
  ["w0", "w1", "w2", "w3"].forEach((t, k) => {
    s.addShape(pres.shapes.RECTANGLE, { x: X + k * ww, y: Y2, w: ww, h: 0.55, fill: { color: k % 2 ? "CFE5E1" : "A8D3CC" }, line: { color: "FFFFFF", width: 1 }, objectName: "word" });
    txt(s, `INT8 ${t}`, { x: X + k * ww, y: Y2, w: ww, h: 0.55, fontSize: 13, align: "center", valign: "middle" });
  });
  s.addShape(pres.shapes.LINE, { x: X, y: Y2 + 0.72, w: 4 * ww, h: 0, line: { color: DARK, width: 0.75, beginArrowType: "triangle", endArrowType: "triangle" }, objectName: "dimension" });
  txt(s, "32 bits", { x: X, y: Y2 + 0.78, w: 4 * ww, h: 0.3, fontSize: 12, italic: true, color: CAP, align: "center" });
  cap(s, "(b) One macro word holds four INT8 weights or eight INT4 weights.", X, Y2 + 1.15, 5.6);
  bullets(s, ["Lower array VDD cuts the read energy.", "Lower VDD also causes bit errors.", "INT8 and INT4 weights tolerate more bit errors than FP16.", "A compiler flag picks the mode for each tensor or bit plane."], 6.75, 1.75, 6.0, 2.2);
  table(s, [["", "Mode H", "Mode L"],
    ["Array VDD", "1.8 V", "0.85 to 1.0 V"],
    ["Sense time", `${pm(1.8).t_sense_ns.toFixed(1)} ns`, `${pm(1.0).t_sense_ns.toFixed(1)} to ${pm(0.85).t_sense_ns.toFixed(1)} ns`],
    ["Bit error rate", sci(pm(1.8).BER_eff), `${sci(pm(1.0).BER_eff)} to ${sci(pm(0.85).BER_eff)}`],
    ["Read energy / word", `${pm(1.8).E_read_word_pJ.toFixed(1)} pJ`, `${pm(0.85).E_read_word_pJ.toFixed(1)} to ${pm(1.0).E_read_word_pJ.toFixed(1)} pJ`]],
    6.75, 4.15, 6.0, [2.0, 1.7, 2.3]);
  cap(s, "Values from our sky130 Monte Carlo runs (slides 8 and 9).", 6.75, 6.05, 6.0, 0.3);
  s.addNotes("SRAM supply voltage controls most of the memory energy. A lower voltage saves energy. It also causes bit errors. Quantized INT8 and INT4 weights tolerate more bit errors than FP16 weights. We use this tolerance. Mode H keeps the full supply and gives almost zero errors. Mode L lowers the array supply and runs slower. A compiler flag can send critical tensors or high bits to Mode H. One 32-bit macro word holds four INT8 weights or eight INT4 weights.");
}

// ================================================================== 3 deliverables
{
  const s = slide();
  s.addText("Deliverables and status", { placeholder: "title" });
  table(s, [["Deliverable", "What we have in version 1", "Status"],
    ["Bitcell variant", "sky130 OpenRAM dp_cell (8T, 1RW + 1R) [1]. Monte Carlo at 10 supply values, 1000 cells each.", { text: "Done (v1)", options: { color: TEAL, bold: true } }],
    ["Fault-injection framework", "GPU injector for FP16, INT8 and INT4 weights. A SPICE-based fault model drives it.", { text: "Done (v1)", options: { color: TEAL, bold: true } }],
    ["Accuracy vs energy curve", "DistilBERT and GPT-2 curves for INT8 and INT4, with four mode policies.", { text: "Done (v1)", options: { color: TEAL, bold: true } }]],
    0.6, 1.6, 12.1, [3.0, 7.4, 1.7], 15);
  head(s, "This talk", 0.6, 4.1, 6);
  bullets(s, ["Slides 4 to 9: the circuit-level fault model.", "Slides 10 to 13: the framework and the results.", "Slides 14 and 15: limits, next steps and conclusions."], 0.6, 4.55, 7.5, 1.6);
  s.addNotes("The project has three deliverables. The first is the bitcell variant. We use the 8T dual-port cell from the sky130 OpenRAM library. We characterized it with Monte Carlo simulation. The second is the fault-injection framework. It works for FP16, INT8 and INT4 weights. The third is the accuracy-versus-energy curve. We have curves for DistilBERT and GPT-2. Version 2 will refine each item.");
}

// ================================================================== 4 literature
{
  const s = slide();
  s.addText("What we take from the literature", { placeholder: "title" });
  table(s, [["Step", "Method", "Source", "What we take"],
    ["1. Cell failure probability", "Monte Carlo of Vth mismatch; P(fail) per mechanism", "Mukhopadhyay et al. [2]; Chen et al. [3]", "Read, write and access failures; tail estimation"],
    ["2. Fault map", "Per-cell weakness; nested maps across VDD", "Chandramoorthy et al. [4]", "A cell that fails at V also fails below V"],
    ["3. Injection on codes", "Flip stored integer codes, measure accuracy", "Stutz et al. [5]; Gao et al. [6]", "INT8 quantizer; BER sweep on BERT models"]],
    0.6, 1.6, 12.1, [2.6, 3.6, 2.9, 3.0], 14);
  txt(s, [{ text: "Gap. ", options: { bold: true, color: ORANGE } }, { text: "No paper in our set of 58 joins an SRAM fault map, INT4/INT8 transformers and an energy curve. Our framework joins them." }],
    { x: 0.6, y: 4.4, w: 12.1, h: 0.8, fontSize: 17 });
  s.addNotes("We collected 58 papers. We use the methods of five of them. Mukhopadhyay and Chen give the failure probability of one cell. Chandramoorthy turns that probability into a fault map. In that map, a faulty cell stays faulty at lower voltage. Stutz and Gao inject errors into the stored integer codes. No paper in our set joins these steps with an energy curve. Our framework joins them.");
}

// ================================================================== 5 macro
sec("Circuit model");
{
  const s = slide();
  s.addText("Memory under test: sky130 OpenRAM 1 KB macro", { placeholder: "title" });
  const X = 0.6, Y = 1.75;
  s.addShape(pres.shapes.RECTANGLE, { x: X, y: Y, w: 1.15, h: 3.0, fill: { color: MAROON }, line: { type: "none" }, objectName: "decoder" });
  txt(s, "Row decoder + WL drivers", { x: X, y: Y, w: 1.15, h: 3.0, fontSize: 12, color: "FFFFFF", align: "center", valign: "middle" });
  s.addShape(pres.shapes.RECTANGLE, { x: X + 1.25, y: Y, w: 4.2, h: 3.0, fill: { color: "EEF3F1" }, line: { type: "none" }, objectName: "array" });
  for (let r = 0; r < 7; r++) for (let c = 0; c < 10; c++)
    s.addShape(pres.shapes.RECTANGLE, { x: X + 1.42 + c * 0.39, y: Y + 0.18 + r * 0.4, w: 0.3, h: 0.3, fill: { color: r === 3 && c === 7 ? ORANGE : SI }, line: { type: "none" }, objectName: "cell" });
  s.addShape(pres.shapes.RECTANGLE, { x: X + 1.25, y: Y + 3.1, w: 4.2, h: 0.75, fill: { color: TEAL }, line: { type: "none" }, objectName: "periphery" });
  txt(s, "Precharge, 2:1 column mux, 32 sense amps, write drivers", { x: X + 1.35, y: Y + 3.1, w: 4.0, h: 0.75, fontSize: 12, color: "FFFFFF", align: "center", valign: "middle" });
  cap(s, "(a) Floorplan of sky130_sram_1kbyte_1rw1r_32x256_8 [1]: 128 rows × 64 columns of dp_cells. Schematic, not to scale.", X, Y + 4.0, 5.45, 0.55);
  head(s, "Macro", 6.75, 1.75, 6);
  bullets(s, ["256 words of 32 bits, with byte write masks.", "Ports: 1RW (port 0) and 1R (port 1).", "Complete unit: cells, decoder, precharge, sense amps, write drivers.", "Read energy at 1.8 V: about 9.6 pJ per word (OpenRAM .lib)."], 6.75, 2.2, 6.0, 2.3);
  head(s, "Limit", 6.75, 4.6, 6);
  bullets(s, ["Both ports touch the storage nodes Q and QB.", "So a read disturbs the cell like a 6T read. The cell is not read-decoupled."], 6.75, 5.05, 6.0, 1.3);
  s.addNotes("We use the macro sky130_sram_1kbyte_1rw1r_32x256_8 from OpenRAM. It stores 256 words of 32 bits. The array has 128 rows and 64 columns. The macro includes decoders, precharge, sense amplifiers and write drivers. The cell is a dual-port 8T cell. Both ports connect to the storage nodes. Thus a read disturbs the cell like a 6T read. We state this limit in the report.");
}

// ================================================================== 6 simulation setup
{
  const s = slide();
  s.addText("Simulation setup: flattened cards, added mismatch", { placeholder: "title" });
  const F = [["Schematic netlist", "macro .sp [1]"], ["Flattened model cards", "one card per device type"], ["ΔVth per transistor", "delvto, Pelgrom σ"], ["250 columns per netlist", "one test cell each"], ["ngspice", "16 parallel jobs"]];
  F.forEach(([t, u], i) => { box(s, t, 0.6 + i * 2.5, 1.7, 2.05, 1.0, u); if (i < 4) arrow(s, 2.7 + i * 2.5, 2.2, 3.05 + i * 2.5, 2.2); });
  head(s, "What flattening gives", 0.6, 3.25, 6);
  bullets(s, ["ngspice memory falls from 5.6 GB to 0.3 GB.", "Device sizes and model bins stay the same.", "A full macro transient does not converge, so we simulate columns."], 0.6, 3.7, 5.8, 1.8);
  head(s, "What we add back", 6.75, 3.25, 6);
  bullets(s, ["Flattening gives all devices the same mismatch draw.", "We add a random Vth shift to each transistor.", "σ comes from the PDK mismatch slopes [7]."], 6.75, 3.7, 6.0, 1.4);
  table(s, [["Device (W/L in µm)", "σVth"], ["Cell NMOS (0.21/0.15)", "29.8 mV"], ["Cell PMOS (0.14/0.15)", "38.4 mV"]], 6.75, 5.15, 4.5, [3.0, 1.5], 12);
  cap(s, "1000 cells per VDD, 10 VDD values from 0.8 to 1.8 V, TT corner, 27 °C.", 0.6, 5.65, 5.8, 0.3);
  s.addNotes("A full macro transient did not converge in ngspice. Thus we simulate columns. Each netlist holds 250 independent columns with one test cell each. We use the schematic netlist and flattened model cards. Flattening cut memory from 5.6 GB to 0.3 GB. Flattening also removes per-device mismatch. We add mismatch back as a threshold shift on every transistor. The PDK mismatch slopes give a sigma of 29.8 mV for NMOS and 38.4 mV for PMOS. We simulate 1000 cells at each of ten supply values.");
}

// ================================================================== 7 waveforms
{
  const s = slide();
  s.addText("Failure checks in the SPICE waveforms", { placeholder: "title" });
  const W = 3.85, Hh = W * 600 / 840;
  [["wave_write.png", "Step 1: Write", "Q must cross VDD/2 before the write pulse ends. A slow cell is a write failure."],
   ["wave_read.png", "Step 2: Sense", "BL1 − BR1 at sense time must exceed the sense-amp offset (σ = 18 mV)."],
   ["wave_disturb.png", "Step 3: Read disturb", "The low node must stay below the trip point during a read. All cells pass."]].forEach(([f, h, b], i) => {
    const x = 0.6 + i * 4.15;
    s.addImage({ path: path.join(FIG, f), x, y: 1.55, w: W, h: Hh, altText: h + " waveforms, 60 Monte Carlo cells" });
    head(s, h, x, 1.65 + Hh, W);
    txt(s, b, { x, y: 2.05 + Hh, w: W, h: 0.9, fontSize: 14 });
  });
  cap(s, "Gray: 60 Monte Carlo cells at VDD = 0.9 V, TT, 27 °C.  Red: timing limit.  Yellow: ±3σ sense-amp offset band.", 0.6, 6.15, 9.5, 0.3);
  txt(s, "No cell lost data in any idle window (hold check).", { x: 8.9, y: 6.15, w: 3.8, h: 0.3, fontSize: 12, italic: true, color: CAP, align: "right" });
  s.addNotes("These are real waveforms from our Monte Carlo runs at 0.9 V. The first plot shows writes. Each cell must flip before the write pulse ends. The second plot shows reads on port 1. The bitline difference must beat the sense amplifier offset at sense time. The third plot shows the low storage node during a read. It stays far below the trip point. So read disturb is not a problem for this cell. No cell lost data while idle.");
}

// ================================================================== 8 BER
{
  const s = slide();
  s.addText("Fault model: bit error rate vs array VDD", { placeholder: "title" });
  const cl = (x) => Math.max(x, 1e-12), labels = VS.map((v) => v.toFixed(2));
  s.addChart(pres.charts.LINE, [
    { name: "Effective BER", labels, values: VS.map((v) => cl(pm(v).BER_eff)) },
    { name: "Write failure", labels, values: VS.map((v) => cl(0.5 * (pm(v).pw1 + pm(v).pw0))) },
    { name: "Sense failure", labels, values: VS.map((v) => cl(0.5 * (pm(v).p_sense1 + pm(v).p_sense0))) },
  ], Object.assign(chartBase(), {
    x: 0.6, y: 1.45, w: 7.4, h: 4.9, valAxisLogScaleBase: 10, valAxisMinVal: 1e-12, valAxisMaxVal: 1, valAxisLabelFormatCode: "0E+0",
    chartColors: [TEAL, ORANGE, MUSTARD], lineSize: 2, lineDataSymbol: "circle", lineDataSymbolSize: 6,
    showLegend: true, legendPos: "b", showCatAxisTitle: true, catAxisTitle: "Array VDD (V)", showValAxisTitle: true, valAxisTitle: "Probability per bit", objectName: "BER chart",
  }));
  cap(s, "Values below 10⁻¹² are drawn at the axis floor.", 0.6, 6.4, 7.4, 0.3);
  table(s, [["VDD", "Effective BER", "Main cause"],
    ...[1.8, 1.2, 1.1, 1.0, 0.9, 0.85, 0.8].map((v) => { const m = pm(v); const w = 0.5 * (m.pw1 + m.pw0), se = 0.5 * (m.p_sense1 + m.p_sense0); return [`${v.toFixed(2)} V`, sci(m.BER_eff), w > 2 * se ? "Write" : se > 2 * w ? "Sense" : "Write and sense"]; })],
    8.4, 1.6, 4.3, [1.0, 1.6, 1.7], 13);
  bullets(s, ["BER rises fast below 1.0 V.", "Read disturb stays near zero.", "Gaussian tail fits extend the 1000-cell data [2]."], 8.4, 4.75, 4.3, 1.5, 15);
  s.addNotes("This chart shows the effective bit error rate against the array supply. Errors stay at or below one in a billion down to 1.2 V. At 1.0 V the rate is 3.5 in ten million. At 0.9 V the rate rises to almost one in a thousand. Write failure is the main cause at low voltage. Read disturb stays near zero for this cell. We fit Gaussian tails to extend the 1000-sample data.");
}

// ================================================================== 9 energy
{
  const s = slide();
  s.addText("Energy and speed per mode", { placeholder: "title" });
  const labels = VS.map((v) => v.toFixed(2));
  s.addChart(pres.charts.BAR, [{ name: "Read energy per 32-bit word (pJ)", labels, values: VS.map((v) => Number(pm(v).E_read_word_pJ.toFixed(2))) }],
    Object.assign(chartBase(), {
      x: 0.6, y: 1.45, w: 7.4, h: 4.9, barDir: "col", chartColors: [TEAL], showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 10, dataLabelColor: BODY2, dataLabelFontFace: "+mn-lt", dataLabelFormatCode: "0.0",
      showLegend: false, showCatAxisTitle: true, catAxisTitle: "Array VDD (V)", showValAxisTitle: true, valAxisTitle: "Read energy per word (pJ)", valAxisMinVal: 0, barGapWidthPct: 50, objectName: "energy chart",
    }));
  cap(s, "Energy model: bitline charge × 64 columns + periphery from the OpenRAM .lib [1], scaled by VDD².", 0.6, 6.4, 7.4, 0.3);
  table(s, [["VDD", "Read energy", "Relative", "Sense time"],
    ...[1.8, 1.4, 1.2, 1.0, 0.9, 0.85].map((v) => [`${v.toFixed(2)} V`, `${pm(v).E_read_word_pJ.toFixed(2)} pJ`, `${(pm(v).E_read_word_pJ / pm(1.8).E_read_word_pJ).toFixed(2)}`, `${pm(v).t_sense_ns.toFixed(2)} ns`])],
    8.4, 1.6, 4.3, [0.9, 1.25, 0.95, 1.2], 13);
  bullets(s, ["At 1.0 V a read uses 38 % of the 1.8 V energy.", "Sense time grows 7×. Mode L is low power and low speed."], 8.4, 4.5, 4.3, 1.4, 15);
  s.addNotes("This chart shows the read energy for one 32-bit word. At 1.8 V one read uses about 9.6 pJ. At 1.0 V one read uses 3.6 pJ. That is 38 percent of the full-supply energy. The low supply also slows the cell. Sense time grows from 0.2 ns at 1.8 V to 1.4 ns at 1.0 V. Thus Mode L is the low-power and low-speed mode.");
}

// ================================================================== 10 framework
sec("Framework and results");
{
  const s = slide();
  s.addText("Fault-injection framework", { placeholder: "title" });
  const F = [["Quantize", "INT8 per row, INT4 group 128"], ["Pack", "32-bit words, macro order"], ["Locate", "row, column, sense amp"], ["Sample", "stuck-at masks on GPU"], ["Run", "dequantize, evaluate"]];
  F.forEach(([t, u], i) => { box(s, t, 0.6 + i * 2.5, 1.7, 2.05, 1.0, u); if (i < 4) arrow(s, 2.7 + i * 2.5, 2.2, 3.05 + i * 2.5, 2.2); });
  head(s, "Fault model per bit", 0.6, 3.25, 6);
  bullets(s, ["Each failure gives a stuck-at bit. The stuck value depends on the stored data.", "One sense-amp offset applies to a full column. This gives column faults.", "The same random draws apply at every VDD. A faulty cell stays faulty at lower VDD [4]."], 0.6, 3.7, 5.9, 2.4, 15);
  head(s, "Models and metrics", 6.75, 3.25, 6);
  table(s, [["Model", "Task", "Metric", "Clean FP16 / INT8 / INT4"],
    ["DistilBERT [8]", "Emotion, 6 classes", "Accuracy", `${pct(clean(DB, "fp16"))} / ${pct(clean(DB, "int8"))} / ${pct(clean(DB, "int4"))}`],
    ["GPT-2 [9]", "WikiText-2", "Perplexity", `${ppl(clean(G2, "fp16"))} / ${ppl(clean(G2, "int8"))} / ${ppl(clean(G2, "int4"))}`]],
    6.75, 3.7, 5.95, [1.35, 1.5, 1.0, 2.1], 12);
  cap(s, "Scales and zero points stay in Mode H. INT4 keeps embeddings at INT8. 3 to 5 fault maps per point.", 6.75, 5.0, 5.95, 0.5);
  s.addNotes("This slide shows how faults reach the model. We quantize each weight matrix to INT8 or INT4 codes. We pack the codes into 32-bit words in macro order. Each bit then has a row, a column and a sense amplifier. The sampler gives each bit a stuck-at value or no fault. One sense amplifier offset applies to a full column. The same random draws apply at every voltage. Thus a faulty cell stays faulty at lower voltage. We test DistilBERT on emotion classification and GPT-2 on WikiText-2.");
}

// ================================================================== 11 uniform BER
{
  const s = slide();
  s.addText("Check against literature: random bit flips", { placeholder: "title" });
  const bers = [1e-6, 1e-5, 1e-4, 1e-3], labels = ["10⁻⁶", "10⁻⁵", "10⁻⁴", "10⁻³"];
  s.addChart(pres.charts.LINE, ["fp16", "int8", "int4"].map((f) => ({ name: f.toUpperCase(), labels, values: bers.map((b) => { const v = uni(DB, f, b); return v === null ? 0 : Number((100 * v).toFixed(1)); }) })),
    Object.assign(chartBase(), {
      x: 0.6, y: 1.45, w: 7.4, h: 4.9, chartColors: ["9E9E9E", TEAL, ORANGE], lineSize: 2, lineDataSymbol: "circle", lineDataSymbolSize: 6, valAxisMinVal: 0, valAxisMaxVal: 100,
      showLegend: true, legendPos: "b", showCatAxisTitle: true, catAxisTitle: "Bit error rate (uniform, per bit)", showValAxisTitle: true, valAxisTitle: "DistilBERT accuracy (%)", objectName: "uniform BER chart",
    }));
  cap(s, "DistilBERT [8], emotion classification, 1000 test samples, 5 maps per point.", 0.6, 6.4, 7.4, 0.3);
  head(s, "Result", 8.4, 1.6, 4.3);
  bullets(s, ["FP16 fails at 10⁻⁷. An exponent flip makes a huge weight.", "INT8 and INT4 keep full accuracy up to 10⁻³.", `INT8 falls to ${pct(uni(DB, "int8", 1e-2))} at 10⁻².`], 8.4, 2.05, 4.3, 2.4, 15);
  head(s, "Open question", 8.4, 4.55, 4.3);
  txt(s, "[CHECK] Gao et al. [6] report that INT8 holds up to 10⁻². They may count errors per weight. That is 8× fewer errors per bit.", { x: 8.4, y: 5.0, w: 4.3, h: 1.2, fontSize: 14 });
  s.addNotes("First we check the framework against published results. We flip random bits at a fixed rate in DistilBERT. FP16 weights fail at a rate of one in ten million. A flip in the exponent makes a very large weight. INT8 and INT4 weights keep full accuracy up to one in a thousand. Gao and others report that INT8 holds up to one in a hundred. We think that they count one error per weight. That count gives a per-bit rate eight times lower. We will check this in version 2.");
}

// ================================================================== 12 DistilBERT
{
  const s = slide();
  s.addText("DistilBERT: accuracy vs Mode L voltage", { placeholder: "title" });
  const labels = POLV.map((v) => v.toFixed(2));
  const SER = [["int8", "allL", "INT8, all bits in Mode L"], ["int8", "msb1H", "INT8, MSB in Mode H"], ["int4", "allL", "INT4, all bits in Mode L"]];
  s.addChart(pres.charts.LINE, SER.map(([f, k, nm]) => ({ name: nm, labels, values: POLV.map((v) => { const x = sv(DB, f, k, v, mean); return x === null ? 0 : Number((100 * x).toFixed(1)); }) })),
    Object.assign(chartBase(), {
      x: 0.6, y: 1.45, w: 7.4, h: 4.9, chartColors: [TEAL, ORANGE, MUSTARD], lineSize: 2, lineDataSymbol: "circle", lineDataSymbolSize: 6, valAxisMinVal: 0, valAxisMaxVal: 100,
      showLegend: true, legendPos: "b", showCatAxisTitle: true, catAxisTitle: "Mode L array VDD (V)", showValAxisTitle: true, valAxisTitle: "Accuracy (%)", objectName: "DistilBERT policy chart",
    }));
  cap(s, "Mean of 5 fault maps per point. Mode H stays at 1.8 V.", 0.6, 6.4, 7.4, 0.3);
  table(s, [["Policy", "Mode L", "Read energy", "Accuracy"],
    ["INT8, clean", "1.8 V", "1.00×", pct(clean(DB, "int8"))],
    ["INT8, all Mode L", "1.0 V", ex(relE(DB, "int8", "allL", 1.0)), pct(sv(DB, "int8", "allL", 1.0, mean))],
    ["INT8, all Mode L", "0.85 V", ex(relE(DB, "int8", "allL", 0.85)), pct(sv(DB, "int8", "allL", 0.85, mean))],
    ["INT8, MSB in H", "0.85 V", ex(relE(DB, "int8", "msb1H", 0.85)), pct(sv(DB, "int8", "msb1H", 0.85, mean))],
    ["INT4, all Mode L", "0.9 V", ex(relE(DB, "int4", "allL", 0.9)), { text: pct(sv(DB, "int4", "allL", 0.9, mean)), options: { bold: true, color: ORANGE } }]],
    8.4, 1.6, 4.3, [1.6, 0.8, 1.0, 0.9], 12);
  bullets(s, ["Accuracy holds down to 0.9 V.", "One MSB in Mode H moves the safe point to 0.85 V.", "INT4 at 0.9 V uses 22 % of the INT8 1.8 V energy."], 8.4, 4.35, 4.3, 1.8, 15);
  cap(s, "Read energy is relative to INT8 at 1.8 V.", 8.4, 6.1, 4.3, 0.3);
  s.addNotes("Now we use our SRAM fault model in place of random flips. The chart shows accuracy against the Mode L supply. With all bits in Mode L, INT8 accuracy holds down to 0.9 V. At 1.0 V INT8 keeps 92.3 percent at 38 percent of the read energy. At 0.85 V the INT8 accuracy falls to 53 percent. Keeping only the top bit in Mode H holds 92.4 percent at 0.85 V. INT4 stores half the bits of INT8. At 0.9 V INT4 keeps 92.8 percent at 22 percent of the INT8 read energy.");
}

// ================================================================== 13 GPT-2
{
  const s = slide();
  s.addText("GPT-2: more sensitive than DistilBERT", { placeholder: "title" });
  const hl = { bold: true, color: ORANGE };
  table(s, [["Format and policy", "Mode L VDD", "Read energy", "Perplexity"],
    ["INT8, clean", "1.8 V", "1.00×", ppl(clean(G2, "int8"))],
    ["INT8, all bits in Mode L", "1.0 V", ex(relE(G2, "int8", "allL", 1.0)), { text: ppl(sv(G2, "int8", "allL", 1.0, median)), options: hl }],
    ["INT8, all bits in Mode L", "0.9 V", ex(relE(G2, "int8", "allL", 0.9)), ppl(sv(G2, "int8", "allL", 0.9, median))],
    ["INT8, upper 4 bits in Mode H", "0.9 V", ex(relE(G2, "int8", "msbH", 0.9)), { text: ppl(sv(G2, "int8", "msbH", 0.9, median)), options: hl }],
    ["INT8, upper 4 bits in Mode H", "0.85 V", ex(relE(G2, "int8", "msbH", 0.85)), ppl(sv(G2, "int8", "msbH", 0.85, median))],
    ["INT8, embeddings in Mode H", "0.9 V", ex(relE(G2, "int8", "embH", 0.9)), ppl(sv(G2, "int8", "embH", 0.9, median))],
    ["INT4, clean", "1.8 V", ex(relE(G2, "int4", "allL", 1.8) || 0.5), ppl(clean(G2, "int4"))],
    ["INT4, all bits in Mode L", "1.0 V", ex(relE(G2, "int4", "allL", 1.0)), { text: ppl(sv(G2, "int4", "allL", 1.0, median)), options: hl }],
    ["INT4, all bits in Mode L", "0.9 V", ex(relE(G2, "int4", "allL", 0.9)), ppl(sv(G2, "int4", "allL", 0.9, median))]],
    0.6, 1.6, 7.6, [3.2, 1.4, 1.4, 1.6], 13);
  cap(s, "GPT-2 [9] on WikiText-2 (20 × 1024 tokens). Median of 3 fault maps. Energy relative to INT8 at 1.8 V.", 0.6, 5.75, 7.6, 0.5);
  head(s, "Findings", 8.6, 1.6, 4.1);
  bullets(s, ["All bits in Mode L are safe only down to 1.0 V.", "Upper 4 bits in Mode H keep 0.9 V usable.", "Flips in bits 5 to 7 break GPT-2 at BER 10⁻³.", "INT4 embeddings raise perplexity from 33 to 1314. We keep embeddings at INT8."], 8.6, 2.05, 4.1, 3.8, 15);
  s.addNotes("GPT-2 is more sensitive than DistilBERT. With all bits in Mode L, GPT-2 is safe only down to 1.0 V. At 1.0 V the perplexity stays at 32.1 with 38 percent of the read energy. At 0.9 V the model fails. Keeping the upper four bits in Mode H fixes this. Then the perplexity is 32.4 with 66 percent of the energy. Flips in bits 5 to 7 break GPT-2 at a rate of one in a thousand. GPT-2 in INT4 keeps a perplexity of 35.3 at 1.0 V. It uses 25 percent of the INT8 read energy. INT4 embeddings raise perplexity from 33 to 1314. Thus we keep embeddings at INT8.");
}

// ================================================================== 14 limits and next steps
sec("Conclusion");
{
  const s = slide();
  s.addText("Limits of version 1 and next steps", { placeholder: "title" });
  head(s, "Limits of version 1", 0.6, 1.6, 5.5);
  bullets(s, ["TT corner at 27 °C only.", "Gaussian tail fits; no importance sampling yet.", "Sense-amp offset estimated (18 mV), not simulated.", "The write test reads the slow node. It overstates write-1 failures.", "Energy from bitline charge and the OpenRAM .lib.", "Weights only. Scales and LayerNorm stay error-free."], 0.6, 2.05, 5.4, 4.3, 15);
  head(s, "Version 2 tasks", 6.4, 1.6, 6.3);
  table(s, [["Task", "Owner", "Target date"],
    ["Importance sampling; simulated sense amp", "[Owner]", "[Target date]"],
    ["SS and FF corners, 85 °C", "[Owner]", "[Target date]"],
    ["Per-tensor criticality flag from sensitivity", "[Owner]", "[Target date]"],
    ["Llama-3.2-1B and Qwen models in INT4", "[Owner]", "[Target date]"],
    ["Energy cross-check with CACTI and NVSim", "[Owner]", "[Target date]"],
    ["Faults in the KV cache", "[Owner]", "[Target date]"]],
    6.4, 2.05, 6.3, [3.7, 1.1, 1.5], 13);
  s.addNotes("Version 1 has clear limits. We simulate only the typical corner at 27 degrees. We extend the tails with Gaussian fits. Importance sampling comes in version 2. We estimate the sense amplifier offset from device sizes. The write test overstates write failures for stored ones. For version 2 we plan six tasks. We add importance sampling and a simulated sense amplifier. We add the slow and fast corners. We build a per-tensor criticality flag. We test larger INT4 models. We cross-check energy with CACTI and NVSim. We add faults in the KV cache.");
}

// ================================================================== 15 conclusions
{
  const s = slide();
  s.addText("Conclusions", { placeholder: "title" });
  s.addText([
    "The sky130 8T macro stays near error-free down to 1.1 V. Below 1.0 V its bit error rate rises fast.",
    "At 1.0 V a read uses 38 % of the 1.8 V energy. DistilBERT and GPT-2 keep their clean scores there.",
    "Protecting the high bits in Mode H moves the safe voltage lower. GPT-2 needs this more than DistilBERT.",
    "INT4 weights in Mode L give the lowest energy: 0.22× for DistilBERT at 0.9 V.",
  ].map((t, i, a) => ({ text: t, options: { bullet: { type: "number" }, breakLine: i < a.length - 1 } })),
    { x: 0.6, y: 1.6, w: 8.1, h: 3.6, fontFace: "Calibri", fontSize: 18, color: TXT, paraSpaceAfter: 14, margin: 0, valign: "top", isTextBox: true });
  s.addImage({ path: path.join(FIG, "dp_cell.png"), x: 9.2, y: 1.7, w: 3.5, h: 3.5 * 849 / 1227, altText: "dp_cell schematic" });
  cap(s, "dp_cell, sky130 OpenRAM [1].", 9.2, 1.75 + 3.5 * 849 / 1227, 3.5, 0.3);
  txt(s, "Thank you. Questions?", { x: 0.6, y: 5.55, w: 8, h: 0.6, fontSize: 26, color: ORANGE });
  s.addNotes("We close with four points. First, the sky130 8T macro stays near error-free down to 1.1 V. Below 1.0 V its error rate rises fast. Second, a read at 1.0 V uses 38 percent of the full-supply energy. Both models keep their clean scores there. Third, protecting the high bits moves the safe voltage lower. GPT-2 needs this protection more than DistilBERT. Fourth, INT4 weights in Mode L give the lowest energy. Thank you. We welcome your questions.");
}

// ================================================================== 16 references
{
  const s = slide();
  s.addText("References", { placeholder: "title" });
  const R = [
    "[1] VLSIDA (OpenRAM), \"sky130_sram_macros,\" github.com/VLSIDA/sky130_sram_macros.",
    "[2] S. Mukhopadhyay, H. Mahmoodi and K. Roy, \"Modeling of failure probability and statistical design of SRAM array for yield enhancement in nanoscaled CMOS,\" IEEE TCAD, vol. 24, no. 12, Dec. 2005.",
    "[3] G. Chen, D. Sylvester, D. Blaauw and T. Mudge, \"Yield-driven near-threshold SRAM design,\" IEEE TVLSI, vol. 18, no. 11, Nov. 2010.",
    "[4] N. Chandramoorthy et al., \"Resilient low voltage accelerators for high energy efficiency,\" Proc. IEEE HPCA, 2019.",
    "[5] D. Stutz, N. Chandramoorthy, M. Hein and B. Schiele, \"Random and adversarial bit error robustness: Energy-efficient and secure DNN accelerators,\" IEEE TPAMI, vol. 45, no. 3, Mar. 2023.",
    "[6] Z. Gao, J. Deng, P. Reviriego, S. Liu and F. Lombardi, \"Reducing the energy dissipation of large language models (LLMs) with approximate memories,\" Proc. IEEE ISCAS, 2024.",
    "[7] SkyWater Technology and Google, \"SKY130 open-source PDK,\" github.com/google/skywater-pdk.",
    "[8] V. Sanh, L. Debut, J. Chaumond and T. Wolf, \"DistilBERT, a distilled version of BERT,\" arXiv:1910.01108, 2019.",
    "[9] A. Radford et al., \"Language models are unsupervised multitask learners\" (GPT-2), OpenAI, 2019.",
  ];
  s.addText(R.map((t, i) => ({ text: t, options: { breakLine: i < R.length - 1 } })), { x: 0.6, y: 1.5, w: 12.1, h: 4.9, fontFace: "Calibri", fontSize: 13, color: TXT, paraSpaceAfter: 9, margin: 0, valign: "top", isTextBox: true });
  cap(s, "All circuit results are from our ngspice simulations with the SKY130 PDK [7]. Figures are schematic unless stated.", 0.6, 6.55, 12.1, 0.3);
  s.addNotes("This slide lists our references. The circuit results come from our own ngspice simulations with the SKY130 PDK.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT, "slides:", n);
})();
