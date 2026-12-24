"""
TasteTrail Architecture v2 — Verification Test Suite

Tests 5 destinations against the actual POST /api/generate-itinerary endpoint:
1. Godhra 3d Vegetarian      (not in any whitelist, small Indian town)
2. Pune 5d Vegetarian         (previously working well)
3. Jaipur 3d Vegetarian       (previously partial coverage)
4. Tokyo 3d No preference     (international)
5. Kutch 3d Vegetarian        (completely unknown remote destination)

For each: shows actual JSON results, explains every restaurant=null.
"""
import requests
import json
import sys
import io
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = "http://127.0.0.1:8000"
TESTS = [
    ("Godhra", 3, "Vegetarian"),
    ("Pune", 5, "Vegetarian"),
    ("Jaipur", 3, "Vegetarian"),
    ("Tokyo", 3, "No preference"),
    ("Kutch", 3, "Vegetarian"),
]

results = []

for dest, days, diet in TESTS:
    print(f"\n{'='*72}")
    print(f"REQUEST: {dest} | {days} days | {diet}")
    print(f"{'='*72}")

    t0 = time.time()
    try:
        r = requests.post(
            f"{BASE}/api/generate-itinerary",
            json={"destination": dest, "days": days, "diet": diet},
            timeout=300,
        )
    except Exception as e:
        print(f"ERROR: {e}")
        results.append((dest, days, diet, 0, 0, 0, 0, 0, str(e)))
        time.sleep(15)
        continue

    elapsed = time.time() - t0
    print(f"STATUS: {r.status_code} | TIME: {elapsed:.1f}s")

    if r.status_code != 200:
        print(f"ERROR BODY: {r.text[:500]}")
        results.append((dest, days, diet, 0, 0, 0, 0, elapsed, r.text[:200]))
        time.sleep(15)
        continue

    data = r.json()

    # Save full JSON
    fname = f"v2_result_{dest.lower().replace(' ','_')}_{days}d.json"
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    total = 0
    matched = 0
    null_count = 0
    dishes_seen = []
    duplicates = 0
    null_details = []

    for day in data.get("itinerary", []):
        for slot in ["breakfast", "lunch", "evening", "dinner"]:
            meal = day.get(slot)
            if not meal:
                continue
            total += 1

            dish = meal.get("dish", "???")
            rest = meal.get("restaurant")
            rest_name = rest.get("name") if rest and rest.get("name") else None
            rest_city = rest.get("city", "?") if rest else "?"
            rest_dist = rest.get("distance_meters", 0) if rest else 0

            # Duplicate check (simple)
            is_dup = dish.lower().strip() in [d.lower().strip() for d in dishes_seen]
            if is_dup:
                duplicates += 1
            dishes_seen.append(dish)

            if rest_name:
                matched += 1
                dist_str = f"{rest_dist:.0f}m" if rest_dist else "?m"
                print(f"  Day {day['day']} {slot:10s}: {dish:45s} -> {rest_name} ({rest_city}, {dist_str})")
            else:
                null_count += 1
                null_details.append(f"Day {day['day']} {slot}: {dish}")
                print(f"  Day {day['day']} {slot:10s}: {dish:45s} -> ** NULL **")

    print(f"\n  SUMMARY: {matched}/{total} restaurants | "
          f"{len(set(d.lower().strip() for d in dishes_seen))} unique dishes | "
          f"{duplicates} duplicates | {elapsed:.1f}s")

    if null_details:
        print(f"  NULL MEALS ({null_count}):")
        for nd in null_details:
            print(f"    - {nd}")

    results.append((dest, days, diet, total, matched, null_count, duplicates, elapsed, ""))

    # Rate limit pause
    if TESTS.index((dest, days, diet)) < len(TESTS) - 1:
        print(f"\n  (Waiting 15s before next test...)")
        time.sleep(15)

# Final summary
print(f"\n\n{'='*72}")
print("FINAL SUMMARY")
print(f"{'='*72}")
print(f"{'Destination':<15s} {'Days':<5s} {'Diet':<15s} {'Meals':<6s} {'Rest':<5s} {'Null':<5s} {'Uniq':<5s} {'Dups':<5s} {'Time':<8s}")
print("-" * 72)

total_meals = 0
total_matched = 0
total_null = 0

for dest, days, diet, meals, rest, null, dups, elapsed, err in results:
    total_meals += meals
    total_matched += rest
    total_null += null
    print(f"{dest:<15s} {days:<5d} {diet:<15s} {meals:<6d} {rest:<5d} {null:<5d} {'?':<5s} {dups:<5d} {elapsed:.1f}s")

print("-" * 72)
if total_meals > 0:
    pct = 100 * total_matched / total_meals
    print(f"TOTAL: {total_matched}/{total_meals} = {pct:.1f}% coverage")
else:
    print("No meals generated.")
