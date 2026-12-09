# Regenerate the "overlap" block in shadowrocket.conf.
# Why: the full proxy.txt (27k lines) + direct.txt (108k lines) exceed the iOS VPN memory limit and then
# every remote list silently stops working. Only proxy.txt entries that overlap the China lists change the
# result (everything else falls to FINAL,PROXY anyway), so only those are written into the config.
# Usage: python update_overlap.py [--proxy http://127.0.0.1:7897]
import re, sys, pathlib, urllib.request

HERE = pathlib.Path(__file__).parent
BASE = "https://raw.githubusercontent.com/Loyalsoldier/surge-rules/release/"
handlers = []
if "--proxy" in sys.argv:
    p = sys.argv[sys.argv.index("--proxy") + 1]
    handlers.append(urllib.request.ProxyHandler({"http": p, "https": p}))
opener = urllib.request.build_opener(*handlers)

def parse(name):
    out = []
    for l in opener.open(BASE + name, timeout=60).read().decode("utf-8").splitlines():
        l = l.strip()
        if l and not l.startswith("#"):
            out.append((l[1:], True) if l.startswith(".") else (l, False))
    return out

P, D = parse("proxy.txt"), parse("direct.txt")
d_suffix = {d for d, s in D if s}
d_all = {d for d, _ in D}
d_anc = {".".join(d.split(".")[i:]) for d, _ in D for i in range(len(d.split(".")))}
keep = []
for p, suf in P:
    parts = p.split(".")
    # overlap = some name is covered by both entries = one entry is an ancestor-or-self of the other
    if any(".".join(parts[i:]) in d_suffix for i in range(len(parts))) or p in d_all or (suf and p in d_anc):
        keep.append((p, suf))
if len(keep) < 50:
    sys.exit(f"only {len(keep)} overlap entries, refusing to write (lists broken?)")

BEGIN, END = "# >>> 4.", "# <<< 4."
path = HERE / "shadowrocket.conf"
text = path.read_text(encoding="utf-8")
start, end = text.index(BEGIN), text.index(END)
BEGIN_LINE = text[start:].splitlines()[0]
policy = next(l for l in text[start:end].splitlines() if l.startswith("DOMAIN")).rsplit(",", 1)[1]
block = [BEGIN_LINE,
         f"# Non-China entries of proxy.txt that also appear in the China lists ({len(keep)} entries).",
         "# The rest of proxy.txt is left out on purpose: those names fall to FINAL anyway, and the full",
         "# list is too big for the iOS VPN memory limit (all remote lists silently stop working)."]
block += [f"{'DOMAIN-SUFFIX' if s else 'DOMAIN'},{p},{policy}" for p, s in keep]
text = text[:start] + "\n".join(block) + "\n" + text[end:]
path.write_text(text, encoding="utf-8", newline="\n")
print(f"proxy.txt {len(P)}, direct.txt {len(D)}, overlap {len(keep)}")
