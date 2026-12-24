import sys
import io
import time
import json
import requests

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from diversity_service import are_dishes_duplicate

BASE_URL = "http://127.0.0.1:8000"

TEST_CASES = [
    ("Godhra", 3, "Vegetarian"),
    ("Pune", 5, "Vegetarian"),
    ("Pune", 7, "Vegetarian"),
    ("Pune", 12, "Vegetarian"),
    ("Tokyo", 5, "No preference"),
    ("Jaipur", 3, "Vegetarian"),
    ("Paris", 3, "No preference"),
    ("Bangkok", 5, "Halal"),
    ("Kutch", 3, "Vegetarian"),
]

reports = []

for dest, days, diet in TEST_CASES:
    print(f"\n{'='*75}")
    print(f"RUNNING TEST: {dest} | {days} days | {diet}")
    print(f"{'='*75}")
    
    t0 = time.time()
    try:
        resp = requests.post(
            f"{BASE_URL}/api/generate-itinerary",
            json={"destination": dest, "days": days, "diet": diet},
            timeout=300
        )
    except Exception as e:
        print(f"FAILED: {e}")
        continue
    
    elapsed = time.time() - t0
    print(f"HTTP Status: {resp.status_code} in {elapsed:.2f}s")
    
    if resp.status_code != 200:
        print(f"Error detail: {resp.text[:500]}")
        continue
        
    data = resp.json()
    
    # Save actual response JSON
    filename = f"phase4h_{dest.lower()}_{days}d_{diet.lower().replace(' ', '_')}.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Saved response JSON to {filename}")
    
    # Analyze dishes, categories, places, duplicates
    itinerary = data.get("itinerary", [])
    total_meals = 0
    all_dishes = []
    duplicate_pairs = []
    assigned_places = 0
    null_places = 0
    cuisines_seen = set()
    
    for day in itinerary:
        d_num = day.get("day")
        for slot in ["breakfast", "lunch", "evening", "dinner"]:
            meal = day.get(slot)
            if not meal:
                continue
            total_meals += 1
            dish = meal.get("dish", "")
            cuisines_seen.add(meal.get("cuisine", ""))
            rest = meal.get("restaurant")
            
            # Check duplicate against all previous dishes on this trip
            for prev in all_dishes:
                if are_dishes_duplicate(dish, prev):
                    duplicate_pairs.append((dish, prev))
                    break
            all_dishes.append(dish)
            
            if rest and rest.get("name"):
                assigned_places += 1
                r_name = rest.get("name")
                r_dist = rest.get("distance_meters")
                dist_str = f"{r_dist:.0f}m" if r_dist else "?"
                print(f"Day {d_num:2d} {slot:10s}: {dish:38s} -> {r_name} ({dist_str})")
            else:
                null_places += 1
                print(f"Day {d_num:2d} {slot:10s}: {dish:38s} -> [No Place Card]")

    # Check for forbidden synthetic placeholders
    synthetic_count = sum(
        1 for d in all_dishes
        if any(bad in d.lower() for bad in ["traditional", "specialty", "platter", "regional dish", "regional specialty"])
        and len(d.split()) <= 3
    )

    report_entry = {
        "destination": dest,
        "days": days,
        "diet": diet,
        "total_meals": total_meals,
        "unique_foods": len(set(all_dishes)),
        "duplicate_foods": len(duplicate_pairs),
        "synthetic_dishes": synthetic_count,
        "food_place_matches": assigned_places,
        "food_place_null_count": null_places,
        "cuisines": list(cuisines_seen),
        "total_generation_time": round(elapsed, 2),
    }
    reports.append(report_entry)

    print(f"\n--- SUMMARY: {dest} ({days}d, {diet}) ---")
    print(f"Total Meals: {total_meals}")
    print(f"Unique Foods: {len(set(all_dishes))}/{total_meals}")
    print(f"Duplicate Foods: {len(duplicate_pairs)}")
    if duplicate_pairs:
        for d1, d2 in duplicate_pairs:
            print(f"  * Duplicate collision: '{d1}' vs '{d2}'")
    print(f"Food-Place Matches: {assigned_places}/{total_meals}")
    print(f"Food-Place Null Count: {null_places}/{total_meals}")
    print(f"Total Generation Time: {elapsed:.2f}s")
    
    # Brief pause to respect Groq rate limits
    time.sleep(2)

print("\n\n" + "="*85)
print("PHASE 4H FINAL PERFORMANCE MATRIX")
print("="*85)
print(f"{'Destination':<10} {'Days':<5} {'Diet':<15} {'Meals':<6} {'Unique':<7} {'Dups':<5} {'Places':<7} {'Nulls':<6} {'Time(s)':<8}")
print("-" * 85)
for r in reports:
    print(f"{r['destination']:<10} {r['days']:<5} {r['diet']:<15} {r['total_meals']:<6} {r['unique_foods']:<7} {r['duplicate_foods']:<5} {r['food_place_matches']:<7} {r['food_place_null_count']:<6} {r['total_generation_time']:<8.2f}")
print("="*85)

with open("phase4h_final_report.json", "w", encoding="utf-8") as f:
    json.dump(reports, f, indent=2)
