import sys
import io
import time
import json
import requests

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from diversity_service import are_dishes_duplicate

BASE_URL = "http://127.0.0.1:8000"

test_cases = [
    ("Godhra", 3, "Vegetarian"),
    ("Pune", 5, "Vegetarian")
]

for dest, days, diet in test_cases:
    print(f"\n{'='*70}")
    print(f"TESTING REAL ENDPOINT: {dest} | {days} days | {diet}")
    print(f"{'='*70}")
    
    t0 = time.time()
    try:
        resp = requests.post(
            f"{BASE_URL}/api/generate-itinerary",
            json={"destination": dest, "days": days, "diet": diet},
            timeout=300
        )
    except Exception as e:
        print(f"Request failed: {e}")
        continue
    
    total_time = time.time() - t0
    print(f"HTTP Status: {resp.status_code}")
    print(f"Total Time: {total_time:.2f}s")
    
    if resp.status_code != 200:
        print(f"Error body: {resp.text[:500]}")
        continue
        
    data = resp.json()
    
    # Save raw JSON
    filename = f"baseline_inspect_{dest.lower()}_{days}d.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Saved response to {filename}")
    
    # Analyze dishes, restaurants, duplicates
    itinerary = data.get("itinerary", [])
    total_meals = 0
    null_restaurants = 0
    assigned_restaurants = 0
    all_dishes = []
    duplicate_pairs = []
    
    for day in itinerary:
        d_num = day.get("day")
        for slot in ["breakfast", "lunch", "evening", "dinner"]:
            meal = day.get(slot)
            if not meal:
                continue
            total_meals += 1
            dish = meal.get("dish", "")
            rest = meal.get("restaurant")
            
            # Check duplicate against all previous dishes
            for prev in all_dishes:
                if are_dishes_duplicate(dish, prev):
                    duplicate_pairs.append((dish, prev))
                    break
            all_dishes.append(dish)
            
            if rest and rest.get("name"):
                assigned_restaurants += 1
                r_name = rest.get("name")
                r_city = rest.get("city", "")
                r_dist = rest.get("distance_meters")
                dist_str = f"{r_dist:.0f}m" if r_dist else "?"
                print(f"Day {d_num} {slot:10s}: {dish:35s} -> {r_name} ({r_city}, {dist_str})")
            else:
                null_restaurants += 1
                print(f"Day {d_num} {slot:10s}: {dish:35s} -> [NULL RESTAURANT]")

    print(f"\n--- METRICS FOR {dest} ({days} days) ---")
    print(f"Total Meals: {total_meals}")
    print(f"Assigned Restaurants: {assigned_restaurants}")
    print(f"Null Restaurants: {null_restaurants}")
    print(f"Unique Dishes: {len(set(all_dishes))}/{total_meals}")
    print(f"Duplicate Dishes Count: {len(duplicate_pairs)}")
    if duplicate_pairs:
        for d1, d2 in duplicate_pairs:
            print(f"  * Duplicate: '{d1}' collides with '{d2}'")
    print(f"Total Time: {total_time:.2f}s")
