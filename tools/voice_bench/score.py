import json, sys, statistics as st
def classify(r):
    s, e = r["start"], r["end"]
    if r["onset"] is None: return "raté"
    if r["onset"] < s - 0.15: return "faux départ"
    if r["endAt"] == float("inf") or r["endAt"] is None: return "jamais clos"
    if r["endAt"] < e - 0.05: return "coupé"
    return "ok"
for f in sys.argv[1:]:
    rows = json.load(open(f))
    print("==", f)
    groups = {}
    for r in rows:
        key = (r["noise"], r["snr"])
        groups.setdefault(key, []).append(r)
    for (n, snr), rs in groups.items():
        cls = [classify(r) for r in rs]
        ok = [r for r, c in zip(rs, cls) if c == "ok"]
        lat = [r["endAt"] - r["end"] for r in ok]
        on = [r["onset"] - r["start"] for r in ok]
        bad = ", ".join(f'{r["phrase"]}:{c}' for r, c in zip(rs, cls) if c != "ok")
        print(f'{n:12} {str(snr):>4}  ok {len(ok)}/{len(rs)}  départ {st.median(on)*1000 if on else float("nan"):5.0f} ms  fin {st.median(lat)*1000 if lat else float("nan"):5.0f} ms (max {max(lat)*1000 if lat else float("nan"):5.0f})  {bad}')
