import os, sys
d = sys.argv[1]
def fmt(n):
    if n < 1024: return f"{n} B"
    v = n
    for u in ("KiB", "MiB", "GiB", "TiB"):
        v /= 1024
        if v < 1024: break
    return f"{v:.0f} {u}" if v >= 10 else f"{v:.1f} {u}"
names = sorted(f for f in os.listdir(d) if f != "MANIFEST.txt" and not f.startswith("."))
with open(os.path.join(d, "MANIFEST.txt"), "w") as o:
    for f in names:
        o.write(f"{f} [{fmt(os.path.getsize(os.path.join(d, f)))}]\n")
