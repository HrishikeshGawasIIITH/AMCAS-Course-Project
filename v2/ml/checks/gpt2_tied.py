"""Why GPT-2 fails at ~2e-6 BER: MSB (-128 LSB) hits in the tied wte/lm_head vs the same number of hits in MLP weights."""
import torch, math
from transformers import AutoTokenizer, AutoModelForCausalLM
from datasets import load_dataset
dev = "cuda"
tok = AutoTokenizer.from_pretrained("gpt2"); m = AutoModelForCausalLM.from_pretrained("gpt2").to(dev).eval()
txt = "\n\n".join(load_dataset("Salesforce/wikitext", "wikitext-2-raw-v1", split="test")["text"])
win = tok(txt, return_tensors="pt").input_ids[0][:4 * 1024].reshape(4, 1024).to(dev)
@torch.no_grad()
def ppl():
    return math.exp(min(sum(m(win[i:i+1], labels=win[i:i+1]).loss.item() for i in range(4)) / 4, 20))
P = dict(m.named_parameters()); orig = {k: v.detach().clone() for k, v in P.items()}
print("tied:", m.lm_head.weight.data_ptr() == m.transformer.wte.weight.data_ptr(), "clean ppl %.1f" % ppl())
g = torch.Generator(device=dev).manual_seed(0)
def hit(names, k):
    with torch.no_grad():
        for n in names: P[n].copy_(orig[n])
        for n in names:
            W = P[n].view(-1); s = orig[n].abs().max() / 127
            idx = torch.randint(0, W.numel(), (k // len(names),), device=dev, generator=g)
            pos = W[idx] >= 0                    # stored bit7 = 0 -> read as 1: value - 128 LSB
            W[idx] = torch.where(pos, W[idx] - 128 * s, W[idx])
    r = ppl()
    with torch.no_grad():
        for n in names: P[n].copy_(orig[n])
    return r
kinds = ["wpe.weight","attn.c_attn.weight","attn.c_proj.weight","mlp.c_fc.weight","mlp.c_proj.weight"]
for kd in kinds:
    names = ["transformer."+kd] if kd.startswith("wpe") else [f"transformer.h.{i}.{kd}" for i in range(12)]
    print(kd, "max|w| %.2f" % max(orig[n].abs().max().item() for n in names), " ".join("k=%d: %.3g" % (k, hit(names, k)) for k in (12, 120, 600)), flush=True)
