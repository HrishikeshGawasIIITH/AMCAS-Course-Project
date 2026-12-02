# Reference reading list: precision-scalable 8T/10T SRAM for quantized transformers

Selected from OpenAlex (IEEE DOIs only, ranked by citations). Citation counts are OpenAlex counts as of 2026-11.
PDFs are in the subfolders; `failed.csv` (if present) lists anything the proxy could not fetch.

## 1_surveys_overview: read these first
| Paper | Venue / year | Cites | Why it matters |
|---|---|---|---|
| Sze, Chen, Yang, Emer. Efficient Processing of DNNs: A Tutorial and Survey | Proc. IEEE 2017 | ~4600 | Whole-stack picture of DNN hardware: dataflow, memory hierarchy, quantization. Start here. |
| Deng, Li, Han, Shi, Xie. Model Compression and Hardware Acceleration for NNs | Proc. IEEE 2020 | ~1050 | Quantization, pruning, and the hardware that exploits them. |
| Yu et al. Compute-in-Memory Chips for Deep Learning | IEEE CAS Mag. 2021 | ~420 | SRAM-based macros, where the 8T cell shows up. |
| Jhang, Xue, Hung, Chang, Chang. Challenges and Trends of SRAM-Based CIM for AI Edge | TCAS-I 2021 | ~310 | SRAM CIM design issues: variation, precision, energy. |
| Han, Orshansky. Approximate computing: an emerging paradigm | ETS 2013 | ~1150 | Most-cited approximate-computing overview. |
| Xu, Mytkowicz, Kim. Approximate Computing: A Survey | IEEE D&T 2016 | ~580 | Survey across the stack, including approximate storage. |
| Chakraborty et al. Resistive Crossbars as Approximate Hardware Building Blocks for ML | Proc. IEEE 2020 | ~150 | Treats analog non-idealities as tolerable error for ML. |
| Shuvo et al. Efficient Acceleration of DL Inference on Edge Devices | Proc. IEEE 2022 | ~510 | Edge inference review, includes quantization. |
| Jiang et al. Approximate Arithmetic Circuits: A Survey | Proc. IEEE 2020 | ~380 | Compute-side approximation; useful contrast to storage-side. |
| Itoh, Sasaki, Nakagome. Trends in low-power RAM circuit technologies | Proc. IEEE 1995 | ~250 | Older but a classic SRAM low-power overview. |

## 2_sram_bitcells_stability: bitcell and low-voltage background
Grossar (read stability / write-ability analysis), Agarwal (variation-aware embedded memory), Chang IBM 8T, Verma 8T sub-Vt,
Calhoun sub-threshold SRAM, Chang 10T sub-threshold, Kulkarni Schmitt-trigger 10T, and the Chang/Mohapatra/Roy
priority-based 6T/8T hybrid array. The last one is the closest prior art to a criticality-driven dual-mode cell.

## 3_dnn_resilience_fault_injection: error models and injection
Minerva (SRAM voltage scaling with fault mitigation), Ares (fault-injection framework), permanent-fault study on a systolic
array, FPGA on-chip-memory undervolting (measured BRAM fault rates), Bit-Flip Attack (bit-position sensitivity of
quantized nets), a reliability review for safety-critical ANNs, and a functional-safety paper for systolic accelerators.

Added later (fault-injection tooling, all IEEE): PyTorchFI (DSN-W 2020), TensorFI (ISSREW 2018), and Li et al.,
"Understanding Error Propagation in DNN Accelerators and Applications" (IEEE D&T 2025 version of the SC'17 paper).

## 4_quantization_transformers (arXiv preprints, not IEEE)
- Gholami et al., A Survey of Quantization Methods for Efficient Neural Network Inference (arXiv 2103.13630): the quantization survey.
- Kim et al., I-BERT: integer-only BERT quantization (arXiv 2101.01321).
- Xiao et al., SmoothQuant: W8A8 post-training quantization for LLMs (arXiv 2211.10438).
- Dettmers et al., LLM.int8() (NeurIPS 2022, arXiv 2208.07339): activation outliers in transformers.

## Still missing
- Mittal, "A Survey of Techniques for Approximate Computing" (ACM CSUR 2016): ACM, no open copy found.
- An INT4 weight-only transformer paper (GPTQ / AWQ) if the benchmark uses 4-bit weights.
