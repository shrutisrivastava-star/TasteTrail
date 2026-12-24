"""Quick baseline test: Godhra 3d Vegetarian against current implementation."""
import requests, json, sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = "http://127.0.0.1:8000"

def test(dest, days, diet):
    print(f"\n{'='*70}")
    print(f"REQUEST: {dest} | {days}d | {diet}")
    t0 = time.time()
    r = requests.post(f"{BASE}/api/generate-itinerary", json={"destination":dest,"days":days,"diet":diet}, timeout=300)
    elapsed = time.time() - t0
    print(f"STATUS: {r.status_code} | TIME: {elapsed:.1f}s")
    if r.status_code != 200:
        print(f"ERROR: {r.text[:500]}")
        return
    data = r.json()
    fname = f"baseline_{dest.lower().replace(' ','_')}_{days}d.json"
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    total = null = 0
    for day in data.get("itinerary", []):
        for k in ["breakfast","lunch","evening","dinner"]:
            m = day.get(k)
            if not m: continue
            total += 1
            rest = m.get("restaurant")
            rn = rest["name"] if rest and rest.get("name") else "NULL"
            rc = rest.get("city","?") if rest else "?"
            status = "OK" if rest and rest.get("name") else "** NULL **"
            print(f"  Day {day['day']} {k:10s}: {m['dish']:45s} -> {status} {rn if status=='OK' else ''}")
            if status == "** NULL **": null += 1
    print(f"\n  RESULT: {total-null}/{total} restaurants ({100*(total-null)/max(total,1):.0f}%)")
    print(f"  Saved: {fname}")

test("Godhra", 3, "Vegetarian")
