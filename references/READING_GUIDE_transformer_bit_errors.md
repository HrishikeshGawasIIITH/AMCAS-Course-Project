# Bit-error injection on quantized transformers: what exists and what to read

Question: has anyone taken an SRAM/memory fault map or BER model and tested it on INT4/INT8 quantized transformers, and do they
give a method and test bench you can reproduce?

Short answer, from the papers I found and read (folder `7_transformer_bit_errors/`, 12 PDFs):
- Nobody combines all of: measured SRAM fault map + INT4/INT8 transformer + energy curve + released test bench.
- Closest on the experiment: **Gao et al., ISCAS 2024** (INT8 BERT vs BER, SRAM power savings). Method is described; no code.
- Closest on INT4 with released code: **WOLF, IEEE TC 2025** (segment-wise INT4 / mixed INT4-INT8 LLMs, hard faults up to BER 1e-2,
  simulator at github.com/g4sd/wolf). Memory is NVM (RRAM/PCM), not SRAM.
- Richest written error model: **SAFT, IEEE TVLSI 2026** (single/multi-bit mix, BER 1e-10 to 1e-5, FP16/FP8/INT8 weights, perplexity). DRAM-PIM, not SRAM; I found no code link.
- Bit-position tiers and a dual-partition, dual-voltage SRAM: **UEP, MICRO 2026 preprint (AMD)**. Floating-point only (FP16/BF16/FP32).
- Code you can run today: GoldenTransformer (github.com/FuzzyNum/goldentransformer), NeuralFuse (github.com/IBM/NeuralFuse, CNNs only), FlipGuard
  (github.com/UNITES-Lab/FlipGuard, floating point). None is INT4/INT8 + SRAM + energy.

"PDF p." = page of the downloaded file. Printed pages given where I verified them.

## Read in this order

### 1. Gao, Deng, Reviriego, Liu, Lombardi, ISCAS 2024 (5 pages) - read all of it first
Models: ALBERT, DistilBERT, TinyBERT (Hugging Face checkpoints), task: 6-class sentence emotion classification. Formats: Float16 and INT8.
- Sec. II-C (PDF p. 2): per-row asymmetric INT8 quantizer, Eq. (8)-(11) (scale S, zero point Z).
- Sec. II-E and Fig. 2 (PDF p. 2-3): SRAM power vs BER taken from a 28 nm voltage-scaled SRAM: 71.6% dynamic / 46.9% static saving at BER 1e-2;
  BERs evaluated: 1e-6, 1e-4, 1e-3, 1e-2. This is the only place in this set where a BER is tied to an SRAM power number.
- Sec. III-B and IV-B (PDF p. 3-4): injection protocol: flip one chosen bit position in randomly selected weights (per-bit sensitivity), then flip a
  random bit at rate BER (Fig. 7 for Float16, Fig. 11 for INT8).
- Sec. V, Table IV (PDF p. 4): INT8 DistilBERT/TinyBERT keep error-free accuracy up to BER 1e-2, ALBERT up to 1e-3 (weight sharing makes it worse); Float16 collapses at 1e-4.
- Limits: small models, one task, weights only, uniform random bits, no code or test-bench link, no per-voltage fault map.

### 2. WOLF, Wang et al., IEEE TC 74(10), Oct 2025
Models: GPT2-XL, BLOOM-7B1, OPT-6.7B, LLaMA3-8B, LLaMA2-13B on PIQA and ARC; segment-wise INT4, mixed INT4/INT8, E2M1 outlier mode, FP32 baseline.
- Sec. V-VI, p. 3396 (Figs. 9-10): faults in outlier weights hurt far more than faults in regular weights (outlier ratio 0.5%, random BER 1e-3).
  Directly supports a "criticality" split of weights.
- Evaluation setup and code footnote, p. 3398: simulator available at github.com/g4sd/wolf; PyTorch, RTX 3090.
- Fault model: stuck-at faults (SAR / SAW) at memory-row level, BER up to 1e-2 (PDF p. 3, 7). Hard, persistent faults match SRAM weak cells better than transient flips.
- Limits: NVM faults, area/overhead of a Bloom-filter map is the paper's real subject; there is no voltage or SRAM energy model.

### 3. SAFT, Wang et al., IEEE TVLSI 2026
Models: Qwen3-1.7B and Llama-3.2-1B; metric: WikiText-2 perplexity, LAMBADA for cross-dataset check; FP16/FP8/INT8 weights (no INT4).
- Sec. III error model (PDF p. 3-5): BER set 1e-10 ... 1e-5; each event is single-bit (SBF) with P = 0.77 or local multi-bit (MBF) with P = 0.23;
  MBF placed by access-weighted sampling; event count normalized so expected flipped bits = BER x stored bits (Eq. 1-6, p. 4).
- Format-aware injection for FP16/FP8/INT8 (PDF p. 5-6): flips act on the stored encoding, so an INT code bit's effect depends on position, scale and zero point.
- Metric: relative PPL increase, Eq. (23), p. 9. Compare against SEC-DED / DEC / TEC baselines (Sec. V).
- Limits: DRAM-PIM, very low BER range; no code link found. Good template for writing your injector and metric even though the memory is different.

### 4. UEP, Mubarik et al., MICRO 2026 preprint (arXiv 2607.19623)
16 workloads (transformers and CNNs), FP16/BF16/FP32 only.
- Sec. 3 fault model and protocol (PDF p. 2-4): deterministic single-bit flips at each bit position, random flips, continuous noise; statistical protocol p. 4.
- Sec. 4.1 (PDF p. 4-5): bit-sensitivity transition, thresholds X_safe per data type (FP16: 6, BF16: 4, FP32: 15 safe LSBs).
- Sec. 5.3 and Sec. 6 (PDF p. 9-11): dual-partition SRAM, non-critical partition at lower voltage (17% gross BF16 read energy), 4% area overhead, RTL-synthesized codec.
- Why it matters: the closest published architecture to your dual-mode idea. Why it does not settle your question: no integer formats, and energy numbers are from a macro model rather than a fault map per voltage.

### 5. Open-source building blocks (skim, then clone)
- **GoldenTransformer** (arXiv 2509.10790, 4 pages): modular fault injection for Hugging Face transformers (weight, activation, layer faults), tested on DistilBERT and GPT-2.
- **NeuralFuse** (NeurIPS 2024): random p% bit-error model derived from Chandramoorthy; energy = SRAM accesses x read energy per access at the chosen voltage; CNNs only (transformers listed as future work). Error-model section PDF p. 5-6.
- **FlipGuard** (EMNLP 2025): random bit flips in floating-point weights/activations/gradients; BERT on SST-2 and GPT-2 on WikiText-103; combining with 4/8-bit quantization is discussed (PDF p. 10), not a main experiment.

### 6. Read only if you need them
- **Resilience Assessment of LLMs under Transient Hardware Faults (ISSRE 2023)**: BERT/GPT-2/T5 with LLTFI, but IR-level faults in the processor, not stored-weight bit errors. Wrong fault model for SRAM weights.
- **WSSR (ICCD 2025)**: CLIP-ViT and Google-ViT weight bit flips; **ETS 2026** and **VTS 2026**: hidden-state and single-bit sensitivity in transformers with low-rank/mitigation; **LM-Fix (ICCD 2025)**: bit-flip attack detection. I only checked setup keywords for these.

## What you would still have to assemble yourself
1. Fault map: Chandramoorthy et al. recipe (folder 6): exponential BER(V), nested maps, p = 0.5 flip in a faulty cell; or WOLF-style stuck-at faults.
2. Quantizer: INT8 per-row asymmetric (Gao Eq. 8-11) or per-channel/group INT4 (GPTQ/AWQ); keep scale and zero-point storage separate so you can protect them.
3. Models: DistilBERT/TinyBERT/ALBERT (SST-2 or emotion), GPT-2 or OPT-125M, one small LLM; metrics: accuracy, WikiText-2 perplexity (SAFT Eq. 23).
4. Injector: GoldenTransformer or your own PyTorch hook on the stored integer codes, not on dequantized floats.
5. Energy: per-access SRAM energy vs voltage from ngspice or a macro model, times access counts; Gao Fig. 2 and Chandramoorthy Eq. (2)-(7) show the form.

## Not obtained
Two directly on-topic preprints by Gao et al. (TechRxiv 2026: "Enabling the Use of Approximate Memories in Quantized LLMs: Dealing with Errors on the
Scaling Factors" and "Dependable Operation of LLMs against Soft Memory Errors: The Quantized KV Cache Scenario") could not be downloaded: TechRxiv served a web page
instead of the PDF. They look like the best fit for scale-factor and KV-cache errors; download them manually from the DOIs 10.36227/techrxiv.177219977.78627442
and 10.36227/techrxiv.177219978.81733697. "Demystifying the Resilience of LLM Inference" (SC 2025, ACM) was not downloaded either.

## Confidence
Read closely: Gao (ISCAS 2024), key pages of WOLF, SAFT, UEP, NeuralFuse. Keyword/setup checks only: FlipGuard, ISSRE, WSSR, ETS, VTS, LM-Fix, GoldenTransformer.
"No code" means I found no repository link in the PDF text; a repository may exist that the paper does not cite.
