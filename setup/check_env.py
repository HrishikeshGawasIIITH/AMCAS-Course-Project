"""Report which parts of the project can run on this machine.

usage:  python setup/check_env.py        (Windows, Linux or WSL; exit code 0 always)

Checks Python packages, GPU, SPICE and layout tools, the PDK, Node packages and the committed data files,
then prints which pipeline stages are ready. Nothing is installed or changed.
"""
import importlib.util, os, shutil, subprocess, sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P = lambda *a: os.path.join(REPO, *a)
ok_all = {}


def has(mod):
    return importlib.util.find_spec(mod) is not None


def line(name, ok, note=""):
    print(f"  [{'ok' if ok else '--'}] {name:<44} {note}")
    return ok


def tool(*names):
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    return None


print(f"repo: {REPO}\npython: {sys.version.split()[0]} ({sys.executable})\n")

print("Python packages")
ana = all([line(m, has(m)) for m in ("numpy", "scipy", "matplotlib")])
md = line("markdown (textbook)", has("markdown"))
torch_ok = cuda = False
if has("torch"):
    import torch
    torch_ok = True
    cuda = torch.cuda.is_available()
    line("torch", True, torch.__version__)
    line("CUDA GPU", cuda, torch.cuda.get_device_name(0) if cuda else "torch.cuda.is_available() is False")
else:
    line("torch", False, "see setup/requirements-ml.txt")
ml = torch_ok and cuda and all([line(m, has(m)) for m in ("transformers", "datasets")])

print("\nSPICE and layout tools")
ng = os.environ.get("NGSPICE") or tool("ngspice", "ngspice_con")
if ng and os.path.isdir(ng):                      # NGSPICE set to a folder: look for the binary inside
    ng = next((os.path.join(ng, b) for b in ("ngspice_con.exe", "ngspice.exe", "ngspice") if os.path.isfile(os.path.join(ng, b))), None)
win_ng = os.path.exists(r"C:\ngspice\Spice64\bin\ngspice_con.exe")
line("ngspice (NGSPICE env or PATH)", bool(ng), ng or "")
if os.name == "nt":
    line(r"C:\ngspice\Spice64\bin\ngspice_con.exe (v1)", win_ng, "v1/spice/mc_cell.py hardcodes this path")
if ng:
    try:
        v = subprocess.run([ng, "-v"], capture_output=True, text=True, timeout=20).stdout
        ver = next((l for l in v.splitlines() if "ngspice-" in l), "").strip()
        line("ngspice version (project used 47)", True, ver)
    except Exception as e:
        line("ngspice runs", False, str(e)[:60])
magic = tool("magic") or (r"/opt/magic/bin/magic" if os.path.exists("/opt/magic/bin/magic") else None)
line("magic (layout, 8.3.698 used)", bool(magic), magic or "")
line("/opt/magic/bin/magic (run_magic.sh)", os.path.exists("/opt/magic/bin/magic"), "" if os.name != "nt" else "Linux/WSL only")
netgen = tool("netgen-lvs", "netgen")
line("netgen (LVS)", bool(netgen), netgen or "")
line("~/tools/netgen_lvs.sh", os.path.exists(os.path.expanduser("~/tools/netgen_lvs.sh")), "setup/link_paths.sh")

print("\nPDK (ignored by git; bash setup/fetch_pdk.sh)")
sky = P("pdk", "sky130_prebuilt", "merged", "sky130A")
pdk = all([line(f, os.path.exists(os.path.join(sky, f))) for f in (
    "libs.tech/ngspice/sky130.lib.spice",
    "libs.ref/sky130_fd_pr/spice/sky130_fd_pr__nfet_01v8__tt.pm3.spice",
    "libs.ref/sky130_fd_pr/spice/sky130_fd_pr__nfet_01v8__mismatch.corner.spice",
    "libs.tech/magic/sky130A.magicrc",
    "libs.tech/netgen/sky130A_setup.tcl")])
v1pdk = line("pdk/sky130_sram_macros (v1 only)", os.path.isdir(P("pdk", "sky130_sram_macros")))

print("\nNode (decks)")
node = tool("node")
line("node", bool(node), node or "")
pptx = line("mid_eval/build/node_modules/pptxgenjs", os.path.isdir(P("mid_eval", "build", "node_modules", "pptxgenjs")),
            "cd mid_eval/build && npm install")

print("\nCommitted data (should always be present)")
data = all([line(f, os.path.exists(P(*f.split("/")))) for f in (
    "v2/fault_model_v2.json", "v2/ml/profile_distilbert.json", "v2/ml/profile_gpt2.json",
    "v2/results/summary_v2.md", "sram8t/sim/v2/stack_tt_27.npz", "v1/fault_params.json")])

print("\nWhat can run here")
stages = [
    ("Figures + tables (v2/plots_v2.py, v1/plots.py)", ana and data),
    ("Fault model rebuild (v2/model/build_model.py)", ana and data),
    ("Textbook (final/textbook/build_textbook.py)", md and data),
    ("ML experiments (v2/ml/run_v2.py)", ml and data),
    ("8T SPICE: sign-off + v2 characterisation", ana and bool(ng) and pdk),
    ("Layout: DRC, extraction, LVS", bool(magic) and bool(netgen) and pdk),
    ("v1 SPICE (OpenRAM dp_cell)", ana and (win_ng if os.name == "nt" else False) and v1pdk),
    ("Decks (final/build/build_final.js)", bool(node) and pptx),
]
for n, ok in stages:
    line(n, ok)
