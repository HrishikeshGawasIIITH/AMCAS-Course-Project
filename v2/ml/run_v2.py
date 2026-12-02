"""v2 experiments on the post-layout 8T fault model.

Usage: python run_v2.py MODEL EXP MAPS OUT_JSONL [args]
  MODEL: distilbert | gpt2
  EXP  : premise            uniform BER on INT8 weights / FP16 weights / FP16 activations / FP16 LayerNorm+bias
         ber V1,V2,..       all regions in mode L: INT8 and INT4, correlated vs iid model (measured BER logged)
         profile VPROBE     KL of every (tensor, bit plane) slice at VPROBE -> profile_<model>.json
         pareto V1,V2,..    policies x budgets (needs the profile) -> accuracy vs energy
         d2d V1,V2,..       chip population: die-to-die z_G ~ N(0,1) per map
"""
import sys, os, json, time, math, torch
import torch.nn.functional as F
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "v1", "ml"))
from sramfault import quantize, dequant, uniform_flip
from sramfault2 import Model8T, inject_codes
from transformers import AutoTokenizer, AutoModelForSequenceClassification, AutoModelForCausalLM
from datasets import load_dataset

name, EXP, MAPS, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
ARG = sys.argv[5] if len(sys.argv) > 5 else ""
HERE = os.path.dirname(os.path.abspath(__file__))
dev = "cuda"
torch.backends.cuda.matmul.allow_tf32 = False
MODEL = Model8T(os.path.join(HERE, "..", "fault_model_v2.json"), os.environ.get("CFG", "tt_27"))
E_BIT = MODEL.m["E_read_bit"]


def e_bit(v):
    import numpy as np
    return float(np.interp(v, MODEL.V, E_BIT))


EH = e_bit(1.8)

# ------------------------------------------------------------------ model, data, metric, KL
if name == "distilbert":
    mid = "bhadresh-savani/distilbert-base-uncased-emotion"
    tok = AutoTokenizer.from_pretrained(mid)
    model = AutoModelForSequenceClassification.from_pretrained(mid).to(dev).eval()
    ds = load_dataset("dair-ai/emotion", split="test").select(range(1000))
    enc = tok(list(ds["text"]), padding=True, truncation=True, max_length=96, return_tensors="pt").to(dev)
    lab = torch.tensor(list(ds["label"]), device=dev)
    cal = load_dataset("dair-ai/emotion", split="train").select(range(256))
    cenc = tok(list(cal["text"]), padding=True, truncation=True, max_length=96, return_tensors="pt").to(dev)

    @torch.no_grad()
    def metric():
        ok = 0
        for s in range(0, lab.numel(), 250):
            lo = model(input_ids=enc.input_ids[s:s + 250], attention_mask=enc.attention_mask[s:s + 250]).logits
            ok += (lo.argmax(-1) == lab[s:s + 250]).sum().item()
        return ok / lab.numel()

    @torch.no_grad()
    def cal_logp():
        return F.log_softmax(model(input_ids=cenc.input_ids, attention_mask=cenc.attention_mask).logits.float(), -1)
    MET, BETTER = "acc", max
else:
    mid = "gpt2"
    tok = AutoTokenizer.from_pretrained(mid)
    model = AutoModelForCausalLM.from_pretrained(mid).to(dev).eval()
    txt = "\n\n".join(list(load_dataset("Salesforce/wikitext", "wikitext-2-raw-v1", split="test")["text"]))
    ids = tok(txt, return_tensors="pt").input_ids[0]
    NW = 20
    win = ids[: NW * 1024].reshape(NW, 1024).to(dev)
    ctxt = "\n\n".join(list(load_dataset("Salesforce/wikitext", "wikitext-2-raw-v1", split="train")["text"][:3000]))
    cwin = tok(ctxt, return_tensors="pt").input_ids[0][: 2 * 512].reshape(2, 512).to(dev)

    @torch.no_grad()
    def metric():
        nll = 0.0
        for s in range(0, NW, 8):
            x = win[s:s + 8]
            nll += model(x, labels=x).loss.float().item() * x.shape[0]
        a = nll / NW
        v = math.exp(min(a, 20.0)) if math.isfinite(a) else 1e9
        return v if math.isfinite(v) else 1e9

    @torch.no_grad()
    def cal_logp():
        return F.log_softmax(model(cwin).logits.float(), -1)
    MET, BETTER = "ppl", min

params = [(n, p) for n, p in model.named_parameters() if p.dim() == 2]
orig = {n: p.detach().clone() for n, p in params}
pdict = dict(params)
small = [(n, p) for n, p in model.named_parameters() if p.dim() == 1]        # LayerNorm weights/biases + biases
orig_small = {n: p.detach().clone() for n, p in small}


def is_emb(n):
    return "wte" in n or "wpe" in n or "embeddings" in n


def layer_of(n):
    for tok_ in n.split("."):
        if tok_.isdigit():
            return int(tok_)
    return -1 if is_emb(n) else 99


def build(fmt):
    img = []
    for n, p in params:
        if fmt == "fp16":
            c = orig[n].half().reshape(-1).view(torch.int16).to(torch.int32) & 0xFFFF
            img.append(dict(n=n, codes=c, w=16, Q=None)); continue
        emb = is_emb(n)
        b = 8 if (fmt == "int8" or emb) else 4
        tr = (name == "gpt2") and not emb
        W = orig[n].t().contiguous() if tr else orig[n]
        Q = quantize(W, b, None if b == 8 else 128)
        img.append(dict(n=n, codes=Q["q"].to(torch.int32), w=b, Q=Q, tr=tr, emb=emb))
    return img


def load(img, codes_list):
    with torch.no_grad():
        for e, c in zip(img, codes_list):
            p = pdict[e["n"]]
            if e["Q"] is None:
                W = torch.nan_to_num(c.to(torch.int16).view(torch.float16).float(), nan=0.0, posinf=6.5e4, neginf=-6.5e4)
            else:
                W = dequant(e["Q"], c.to(torch.uint8))
                if e["tr"]:
                    W = W.t()
            p.copy_(W.reshape(p.shape))


fo = open(OUT, "a")


def log(**r):
    r.update(model=name, metric=MET, cfg=MODEL.cfg)
    fo.write(json.dumps(r) + "\n"); fo.flush()
    print({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)


def energy(img, modes_of, ecc=False):
    """Relative weight-read energy: sum over planes of bits * E_bit(V) / (all-INT8 at 1.8 V)."""
    tot = ref = 0.0
    for e, md in zip(img, modes_of):
        n = e["codes"].numel()
        ref += n * 8 * EH
        for v in md:
            tot += n * (EH if (v is None or v >= 1.79) else e_bit(v) * (72 / 64 if ecc else 1.0))
    return tot / ref


OD = {}          # ti -> code indices kept in mode H (outlier hidden dims of the tied GPT-2 embedding)


def od_energy(img, modes_of):
    """Energy correction for the OD elements: their bits move from mode L to mode H."""
    ref = sum(e["codes"].numel() * 8 for e in img) * EH
    return sum(len(ix) * sum(EH - (EH if (v is None or v >= 1.79) else e_bit(v)) for v in modes_of[ti])
               for ti, ix in OD.items()) / ref


def run_maps(img, modes_of, kind="corr", polarity=False, ecc=False, d2d=False, maps=MAPS, **tag):
    for m in range(maps):
        zG = torch.randn(1, generator=torch.Generator().manual_seed(777 + m)).item() if d2d else 0.0
        st = {}
        out = [inject_codes(e["codes"], e["w"], md, MODEL, 1234 + m, ti, kind, zG, polarity, ecc, st)
               for ti, (e, md) in enumerate(zip(img, modes_of))]
        for ti, ix in OD.items():
            out[ti][ix] = img[ti]["codes"][ix]
        load(img, out)
        log(**tag, kind=kind, polarity=polarity, ecc=ecc, map=m, zG=zG, value=metric(),
            ber=st.get("err", 0) / max(st.get("bits", 1), 1), frac01=st.get("err01", 0) / max(st.get("err", 1), 1),
            energy=energy(img, modes_of, ecc) + (od_energy(img, modes_of) if OD else 0.0))


t0 = time.time()
# ------------------------------------------------------------------ experiments
if EXP == "premise":
    img8, img16 = build("int8"), build("fp16")
    load(img8, [e["codes"] for e in img8]); log(exp="clean", fmt="int8", value=metric())
    load(img16, [e["codes"] for e in img16]); log(exp="clean", fmt="fp16", value=metric())
    bers = [1e-7, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2]
    hooks, state = [], dict(ber=0.0, g=None)

    def act_hook(mod, inp, out):
        if state["ber"] <= 0:
            return out
        h = out.half()
        c = h.reshape(-1).view(torch.int16).to(torch.int32) & 0xFFFF
        c = uniform_flip(c, 16, state["ber"], state["g"])
        r = torch.nan_to_num(c.to(torch.int16).view(torch.float16).float(), nan=0.0, posinf=6.5e4, neginf=-6.5e4)
        return r.reshape(out.shape).to(out.dtype)
    for mod in model.modules():
        if isinstance(mod, torch.nn.Linear) or type(mod).__name__ == "Conv1D":
            hooks.append(mod.register_forward_hook(act_hook))
    for target in ["int8_w", "fp16_w", "fp16_act", "fp16_ln_bias"]:
        for ber in bers:
            for m in range(MAPS):
                g = torch.Generator(device=dev).manual_seed(17 + m)
                load(img8, [e["codes"] for e in img8])
                if target == "int8_w":
                    load(img8, [uniform_flip(e["codes"], 8, ber, g) for e in img8])
                elif target == "fp16_w":
                    load(img16, [uniform_flip(e["codes"], 16, ber, g) for e in img16])
                elif target == "fp16_act":
                    state.update(ber=ber, g=g)
                if target == "fp16_ln_bias":
                    with torch.no_grad():
                        for n, p in small:
                            c = orig_small[n].half().view(torch.int16).to(torch.int32) & 0xFFFF
                            c = uniform_flip(c, 16, ber, g)
                            p.copy_(torch.nan_to_num(c.to(torch.int16).view(torch.float16).float(), nan=0.0, posinf=6.5e4, neginf=-6.5e4))
                v = metric()
                state.update(ber=0.0)
                with torch.no_grad():
                    for n, p in small:
                        p.copy_(orig_small[n])
                log(exp="premise", target=target, ber=ber, map=m, value=v)

elif EXP == "ber":
    Vs = [float(x) for x in ARG.split(",")]
    for fmt in ["int8", "int4"]:
        img = build(fmt)
        load(img, [e["codes"] for e in img]); log(exp="clean", fmt=fmt, value=metric())
        for v in Vs:
            for kind in ["corr", "iid"]:
                run_maps(img, [[v] * e["w"] for e in img], kind=kind, exp="ber", fmt=fmt, V=v, policy="allL")

elif EXP == "profile":
    vp = float(ARG)
    img = build("int8")
    load(img, [e["codes"] for e in img])
    ref = cal_logp(); clean = metric()
    prof = []
    for ti, e in enumerate(img):
        for b in range(e["w"]):
            kl = 0.0
            for m in range(2):
                md = [[None] * x["w"] for x in img]
                md[ti] = [vp if k == b else None for k in range(e["w"])]
                out = [inject_codes(x["codes"], x["w"], mm, MODEL, 4321 + m, tj) if tj == ti else x["codes"]
                       for tj, (x, mm) in enumerate(zip(img, md))]
                load(img, out)
                lp = cal_logp()
                kl += F.kl_div(lp, ref, log_target=True, reduction="none").sum(-1).mean().item() / 2
            load(img, [x["codes"] for x in img])
            prof.append(dict(tensor=e["n"], layer=layer_of(e["n"]), bit=b, n=e["codes"].numel(), kl=kl))
            print(e["n"], b, f"{kl:.3e}", flush=True)
    json.dump(dict(model=name, vprobe=vp, clean=clean, slices=prof), open(os.path.join(HERE, f"profile_{name}.json"), "w"), indent=0)

elif EXP in ("pareto", "d2d"):
    Vs = [float(x) for x in ARG.split(",")]
    prof = json.load(open(os.path.join(HERE, f"profile_{name}.json")))["slices"]
    kl = {(s["tensor"], s["bit"]): s["kl"] for s in prof}
    lkl = {}
    for s in prof:
        lkl[s["layer"]] = lkl.get(s["layer"], 0) + s["kl"]
    for fmt in (["int8", "int4"] if EXP == "pareto" else ["int8"]):
        img = build(fmt)
        load(img, [e["codes"] for e in img]); log(exp="clean", fmt=fmt, value=metric())
        tot = sum(e["codes"].numel() * e["w"] for e in img)

        def greedy(budget):
            # int4 planes reuse the int8 profile of the same bit significance (bit k of 4 ~ bit k+4 of 8)
            items = []
            for ti, e in enumerate(img):
                for b in range(e["w"]):
                    k8 = b + (8 - e["w"])
                    items.append((kl.get((e["n"], k8), 0.0) / e["codes"].numel(), ti, b, e["codes"].numel()))
            items.sort(reverse=True)
            H, used = set(), 0
            for sc, ti, b, n in items:
                if used + n > budget * tot:
                    continue
                H.add((ti, b)); used += n
            return H

        def by_layer(budget):
            H, used = set(), 0
            for L in sorted(lkl, key=lambda x: -lkl[x]):
                for ti, e in enumerate(img):
                    if layer_of(e["n"]) == L and used + e["codes"].numel() * e["w"] <= budget * tot:
                        H |= {(ti, b) for b in range(e["w"])}; used += e["codes"].numel() * e["w"]
            return H

        def modes(v, H):
            return [[None if (ti, b) in H else v for b in range(e["w"])] for ti, e in enumerate(img)]
        for v in Vs:
            if EXP == "d2d":
                for pol, H in [("allL", set()), ("greedy10", greedy(0.10))]:
                    run_maps(img, modes(v, H), d2d=True, exp="d2d", fmt=fmt, V=v, policy=pol)
                continue
            msb = lambda k: {(ti, b) for ti, e in enumerate(img) for b in range(e["w"] - k, e["w"])}
            pols = [("allL", set(), {}), ("allL_pol", set(), dict(polarity=True)), ("allL_ecc", set(), dict(ecc=True)),
                    ("msb1H", msb(1), {}), ("msb2H", msb(2), {})]
            for B in [0.05, 0.10, 0.20, 0.30]:
                pols.append((f"greedy{int(B*100)}", greedy(B), {}))
                pols.append((f"layer{int(B*100)}", by_layer(B), {}))
            pols.append(("greedy10_pol", greedy(0.10), dict(polarity=True)))
            for pn, H, kw in pols:
                fh = sum(e["codes"].numel() for ti, e in enumerate(img) for b in range(e["w"]) if (ti, b) in H) / tot
                run_maps(img, modes(v, H), exp="pareto", fmt=fmt, V=v, policy=pn, frac_H=fh, **kw)
if EXP == "od":
    # GPT-2: protect the K hidden dims with the largest |mean h_final| (calibration text) in the tied wte/lm_head
    Vs = [float(x) for x in ARG.split(",")]
    K = int(os.environ.get("OD_K", "4"))
    prof = json.load(open(os.path.join(HERE, f"profile_{name}.json")))["slices"]
    kl = {(s_["tensor"], s_["bit"]): s_["kl"] for s_ in prof}
    for fmt in ["int8", "int4"]:
        img = build(fmt)
        load(img, [e["codes"] for e in img]); log(exp="clean", fmt=fmt, value=metric())
        with torch.no_grad():
            h = model.transformer(cwin).last_hidden_state.float()
        mh = h.reshape(-1, h.shape[-1]).mean(0)
        dims = mh.abs().topk(K).indices
        ti_w = [e["n"] for e in img].index("transformer.wte.weight")
        nv, dm = pdict["transformer.wte.weight"].shape
        ix = (torch.arange(nv, device=dev)[:, None] * dm + dims[None, :].to(dev)).reshape(-1)
        print("OD dims", dims.tolist(), [round(x, 1) for x in mh[dims].tolist()], flush=True)
        tot = sum(e["codes"].numel() * e["w"] for e in img)

        def greedy(budget):
            items = sorted(((kl.get((e["n"], b + 8 - e["w"]), 0.0) / e["codes"].numel(), ti, b, e["codes"].numel())
                            for ti, e in enumerate(img) for b in range(e["w"])), reverse=True)
            H, used = set(), 0
            for sc, ti, b, n in items:
                if used + n <= budget * tot:
                    H.add((ti, b)); used += n
            return H
        for v in Vs:
            for pn, H in [("allL", set()), ("greedy5", greedy(0.05)), ("greedy10", greedy(0.10))]:
                md = [[None if (ti, b) in H else v for b in range(e["w"])] for ti, e in enumerate(img)]
                fh = sum(e["codes"].numel() for ti, e in enumerate(img) for b in range(e["w"]) if (ti, b) in H) / tot
                OD.clear(); OD[ti_w] = ix
                run_maps(img, md, exp="od", fmt=fmt, V=v, policy=pn + "+od", frac_H=fh + len(ix) * img[ti_w]["w"] / tot, od_k=K)
        OD.clear()
print(f"ALL_DONE {time.time()-t0:.0f}s", flush=True)
