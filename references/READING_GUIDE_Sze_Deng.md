# What to read in Sze (2017) and Deng (2020) for this project

Page numbers: "p." is the printed Proc. IEEE page, "PDF" is the page in the downloaded file.
Sze: p. = PDF + 2294. Deng: p. = PDF + 484.

Neither paper covers SRAM bit errors, voltage-scaling failures, or fault injection. They give you (a) the
quantization background and (b) the accuracy-loss reporting conventions. The bit-error part comes from
Minerva, Ares, and the 6T/8T hybrid paper (folders 2 and 3).

## Sze et al., Efficient Processing of DNNs: A Tutorial and Survey (~2 hours for the parts below)
| Read | Printed / PDF page | What you get |
|---|---|---|
| Sec. VII-A "Reduce Precision" | 2316-2319 / PDF 22-25 | Uniform, log and learned quantization; dynamic fixed point; per-layer bitwidth (4-9 b for AlexNet changes accuracy < 1%); binary/ternary nets with their accuracy losses. Table 3 (PDF 23) is the summary. |
| Energy bullets on 8-b vs 32-b | 2318 / PDF 24 | 8-b add is 3.3x less energy than 32-b fixed add; 8-b multiply 15.5x less; memory energy and area scale about linearly with bits. This is your energy-model starting point. |
| Memory hierarchy energy, Fig. 22 | 2309 / PDF 15 | Relative energy per access for RF, buffer, DRAM. Use it to put SRAM access energy in context. |
| Sec. VI-B "SRAM" | 2315 / PDF 21 | Only SRAM paragraph: in-bitcell MAC with binary weights. Background for why weights live in SRAM. |
| Sec. IV-B/C data sets, Sec. VIII-A | 2306 / PDF 12; 2323 / PDF 29 | How accuracy is reported (top-1/top-5, relative to the 32-b float baseline) and what to report with it. |
Skip: Sections II-III, V (dataflows), the sparsity and pruning half of VII.

## Deng et al., Model Compression and Hardware Acceleration (~2 hours for the parts below)
| Read | Printed / PDF page | What you get |
|---|---|---|
| Sec. III-D.1-2 "Quantization data object / philosophy" | 500-502 / PDF 16-18 | Eq. (23) round-to-nearest quantizer with step length; Eq. (24) optimization form; uniform vs log vs adaptive levels; deterministic vs stochastic rounding; straight-through estimator. This is the quantizer you will write. |
| Sec. III-D.4 "Results" and sensitivity analysis, Table 10 | 506 / PDF 22 | Key finding for you: weights and activations tolerate quantization best; 8-bit is about lossless for CNN inference, 4-bit shows obvious degradation on deep nets; activations are more sensitive than weights. |
| Sensitivity: first/last layer, hyperparameters | 507 / PDF 23 | First and last layers are more sensitive and often kept at 8 b or higher. This directly supports a per-layer "criticality" flag. |
| Sec. IV-B.3 "Quantized Architecture" | ~516 / PDF 32 | Fixed vs variable bitwidth, bit-serial and bit-decomposed hardware. |
| Sec. IV-B.2 PIM, SRAM mention | ~514-515 / PDF 30-31 | Short; just points to SRAM PIM prototypes. |
| Sec. VI-B and VI-C "fair comparison", "testing workloads" | 520-522 / PDF 36-38 | Compare at the same data object; AlexNet/VGG are over-redundant, so use compact models. |
| Appendix B Tables A1-A2 | ~522 / PDF 38 | Reported accuracy of multibit quantization works. |

## How "accuracy change" is computed in these papers
They do not compute it. They quote each cited work's accuracy drop against the FP32 baseline of the same
network (Sze: top-5 error on ImageNet; Deng: top-1/top-5 on CIFAR/ImageNet, perplexity for RNNs).
Your project needs its own loop: take a trained model, quantize it to INT8/INT4 with Eq. (23), flip stored bits at a
bit-error rate p in the weights or activations marked non-critical, and report accuracy against the no-fault
INT8/INT4 baseline. Minerva and Ares show that exact loop.

## Caveats
- Both papers cover CNNs and RNNs. Transformers appear only in passing. For transformer quantization read
  SmoothQuant and LLM.int8() (folder 4).
- My text extraction dropped the contents of Sze Table 3 and Deng Tables 8-10 and A1-A3 (they are images or
  tables). The numbers I quote from Sze (4-b uniform 27.8% loss vs 5% for log base-2 on VGG-16; BWN 0.8%,
  XNOR-Net 11%) come from the running text; read the tables themselves before citing.
