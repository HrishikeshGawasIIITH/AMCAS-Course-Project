"""v1 experiments. Usage: python run_exp.py {distilbert|gpt2} MAPS PARAMS_JSON OUT_JSONL [quick]

E1 uniform random BER (literature comparison, Gao ISCAS'24 style): FP16 / INT8 / INT4 weights
E2 bit-position sensitivity (INT8, one bit position flipped at BER 1e-3)
E3 SRAM physical fault model vs array VDD, policies: allL, msb1H (sign/MSB bit at 1.8 V), msbH (upper half at 1.8 V)
"""
import sys, json, time, math, torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification, AutoModelForCausalLM
from datasets import load_dataset
from sramfault import quantize, dequant, uniform_flip, SramMemory, load_params

name, MAPS, PJ, OUT = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
QUICK = len(sys.argv) > 5
dev = "cuda"
torch.backends.cuda.matmul.allow_tf32 = False

# ------------------------------------------------------------- model + metric
if name == "distilbert":
    mid = "bhadresh-savani/distilbert-base-uncased-emotion"
    tok = AutoTokenizer.from_pretrained(mid)
    model = AutoModelForSequenceClassification.from_pretrained(mid).to(dev).eval()
    ds = load_dataset("dair-ai/emotion", split="test").select(range(1000 if not QUICK else 300))
    enc = tok(list(ds["text"]), padding=True, truncation=True, max_length=96, return_tensors="pt").to(dev)
    lab = torch.tensor(list(ds["label"]), device=dev)

    @torch.no_grad()
    def metric():
        ok = 0
        for s in range(0, lab.numel(), 250):
            lo = model(input_ids=enc.input_ids[s:s + 250], attention_mask=enc.attention_mask[s:s + 250]).logits
            ok += (lo.argmax(-1) == lab[s:s + 250]).sum().item()
        return ok / lab.numel()
    MET = "acc"
else:
    mid = "gpt2"
    tok = AutoTokenizer.from_pretrained(mid)
    model = AutoModelForCausalLM.from_pretrained(mid).to(dev).eval()
    txt = "\n\n".join(list(load_dataset("Salesforce/wikitext", "wikitext-2-raw-v1", split="test")["text"]))
    ids = tok(txt, return_tensors="pt").input_ids[0]
    NW = 20 if not QUICK else 10
    win = ids[: NW * 1024].reshape(NW, 1024).to(dev)

    @torch.no_grad()
    def metric():
        nll = 0.0
        for s in range(0, NW, 8):
            x = win[s:s + 8]
            nll += model(x, labels=x).loss.float().item() * x.shape[0]
        a = nll / NW
        v = math.exp(min(a, 20.0)) if math.isfinite(a) else 1e9
        return v if math.isfinite(v) else 1e9
    MET = "ppl"

# ------------------------------------------------------------- weight memory image
params = [(n, p) for n, p in model.named_parameters() if p.dim() == 2]
orig = {n: p.detach().clone() for n, p in params}
print(name, "2-D weight tensors:", len(params), "params:", sum(p.numel() for _, p in params), flush=True)


def build(fmt):
    img, base = [], 0
    for n, p in params:
        if fmt == "fp16":
            c = orig[n].half().reshape(-1).view(torch.int16).to(torch.int32) & 0xFFFF
            img.append(dict(n=n, codes=c, w=16, base=base, Q=None))
            base += c.numel() * 16
        else:
            emb = is_emb(n)
            b = 8 if (fmt == "int8" or emb) else 4                       # INT4: linear layers only, embeddings INT8
            tr = (name == "gpt2") and not emb                              # GPT-2 Conv1D is (in, out): group along input dim
            W = orig[n].t().contiguous() if tr else orig[n]
            Q = quantize(W, b, None if b == 8 else 128)
            img.append(dict(n=n, codes=Q["q"].to(torch.int32), w=b, base=base, Q=Q, tr=tr, emb=emb))
            base += Q["q"].numel() * b
    return img, base


def is_emb(n):
    return "wte" in n or "wpe" in n or "embeddings" in n


def load(img, codes_list):
    with torch.no_grad():
        for e, c in zip(img, codes_list):
            p = dict(params)[e["n"]]
            if e["Q"] is None:
                W = c.to(torch.int16).view(torch.float16).float()     # int32 -> low 16 bits
                W = torch.nan_to_num(W, nan=0.0, posinf=6.5e4, neginf=-6.5e4)
            else:
                W = dequant(e["Q"], c.to(torch.uint8))
                if e["tr"]:
                    W = W.t()
            p.copy_(W.reshape(p.shape))


fo = open(OUT, "a")
def log(**r):
    r.update(model=name, metric=MET); fo.write(json.dumps(r) + "\n"); fo.flush()
    print(r, flush=True)

modes = load_params(PJ)
VH = max(modes)
t0 = time.time()
for fmt in ["fp16", "int8", "int4"]:
    img, total = build(fmt)
    load(img, [e["codes"] for e in img]); clean = metric()
    log(exp="clean", fmt=fmt, value=clean)
    # E1 uniform BER
    for ber in ([1e-6, 1e-5, 1e-4, 1e-3, 1e-2] if fmt != "fp16" else [1e-7, 1e-6, 1e-5, 1e-4, 1e-3]):
        for m in range(MAPS):
            g = torch.Generator(device=dev).manual_seed(17 + m)
            load(img, [uniform_flip(e["codes"], e["w"], ber, g) for e in img])
            log(exp="uniform", fmt=fmt, ber=ber, map=m, value=metric())
    if fmt == "fp16":
        continue
    # E2 bit position (INT8 only)
    if fmt == "int8":
        for k in range(8):
            for m in range(max(1, MAPS // 2)):
                g = torch.Generator(device=dev).manual_seed(99 + m)
                out = []
                for e in img:
                    c = e["codes"]
                    f = (torch.rand(c.shape, device=dev, generator=g) < 1e-3).to(torch.int32) << k
                    out.append(c ^ f)
                load(img, out)
                log(exp="bitpos", fmt=fmt, bit=k, ber=1e-3, map=m, value=metric())
    # E3 SRAM physical model
    def mode_list(e, pol, V):
        w = e["w"]
        if pol == "embH":
            return [modes[VH] if e["emb"] else modes[V]] * w
        hb = {"allL": w, "msb1H": w - 1, "msbH": w // 2}[pol]          # bits k >= hb go to high mode
        return [modes[VH] if k >= hb else modes[V] for k in range(w)]
    for V in sorted(modes, reverse=True):
        for pol in (["allL"] if V > 1.15 else ["allL", "msb1H", "msbH", "embH"]):
            mobs = [mode_list(e, pol, V) for e in img]
            hbits = sum(e["codes"].numel() * sum(mo is modes[VH] for mo in ml) for e, ml in zip(img, mobs))
            for m in range(MAPS):
                mem = SramMemory(total, seed=1234 + m, device=dev)
                load(img, [mem.inject(e["codes"], e["w"], e["base"], ml, ti) for ti, (e, ml) in enumerate(zip(img, mobs))])
                log(exp="sram", fmt=fmt, V=V, policy=pol, map=m, value=metric(), total_bits=total, frac_H=hbits / total)
    print(f"{fmt} done {time.time()-t0:.0f}s", flush=True)
print("ALL_DONE", flush=True)
