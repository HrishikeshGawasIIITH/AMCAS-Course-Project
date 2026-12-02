import math, torch
from transformers import AutoTokenizer, AutoModelForCausalLM
from datasets import load_dataset
from sramfault import quantize, dequant
dev="cuda"; tok=AutoTokenizer.from_pretrained("gpt2"); model=AutoModelForCausalLM.from_pretrained("gpt2").to(dev).eval()
ids=tok("\n\n".join(list(load_dataset("Salesforce/wikitext","wikitext-2-raw-v1",split="test")["text"])),return_tensors="pt").input_ids[0]
win=ids[:10*1024].reshape(10,1024).to(dev)
@torch.no_grad()
def ppl():
    return math.exp(sum(model(win[s:s+5],labels=win[s:s+5]).loss.item()*5 for s in (0,5))/10)
P={n:p for n,p in model.named_parameters() if p.dim()==2}; O={n:p.detach().clone() for n,p in P.items()}
def setq(names,bits,g,axis_t=False):
    with torch.no_grad():
        for n in P:
            W=O[n]
            if n in names:
                Wt=W.t().contiguous() if axis_t else W
                Q=quantize(Wt,bits,g); D=dequant(Q).reshape(Wt.shape)
                P[n].copy_(D.t() if axis_t else D)
            else: P[n].copy_(W)
print("fp32",ppl())
allm=list(P); emb=[n for n in P if "wte" in n or "wpe" in n]; lin=[n for n in P if n not in emb]
for lbl,names in [("int4 all",allm),("int4 linear only",lin),("int4 wte only",[n for n in P if "wte" in n]),("int4 wpe only",[n for n in P if "wpe" in n])]:
    setq(names,4,128); print(lbl,ppl())
setq(lin,4,128,axis_t=True); print("int4 linear, groups along input dim (Conv1D transposed)",ppl())
for n in ["transformer.wte.weight","transformer.wpe.weight","transformer.h.0.attn.c_attn.weight","transformer.h.11.mlp.c_proj.weight"]:
    W=O[n]; r=W.amax(1)-W.amin(1); print(n, tuple(W.shape), "row range median %.3f max %.3f | absmax %.2f"%(r.median(),r.max(),W.abs().max()))
