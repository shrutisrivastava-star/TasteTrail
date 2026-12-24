"""
Multi-destination real endpoint test.
Tests 6 destinations per user requirements.
"""
import requests
import json
import sys
import time
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = "http://127.0.0.1:8000"

def test_endpoint(destination, days, diet):
    payload = {"destination": destination, "days": days, "diet": diet}
    
    print(f"\n{'='*70}")
    print(f"REQUEST: {destination} | {days} days | {diet}")
    print(f"{'='*70}")
    
    start = time.time()
    try:
        resp = requests.post(f"{BASE}/api/generate-itinerary", json=payload, timeout=300)
    except Exception as e:
        print(f"ERROR: {e}")
        return None
    elapsed = time.time() - start
    
    print(f"STATUS: {resp.status_code} | TIME: {elapsed:.2f}s")
    
    if resp.status_code != 200:
        print(f"ERROR BODY: {resp.text[:500]}")
        return None
    
    data = resp.json()
    
    # Save full JSON
    fname = f"debug_response_{destination.lower().replace(' ','_')}_{days}d_{diet.lower().replace(' ','_')}.json"
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    # Per-meal audit
    total_meals = 0
    null_restaurants = 0
    has_restaurants = 0
    all_dishes = []
    null_meals = []
    
    for day_obj in data.get("itinerary", []):
        day_num = day_obj.get("day", "?")
        for meal_key in ["breakfast", "lunch", "evening", "dinner"]:
            meal = day_obj.get(meal_key)
            if not meal:
                total_meals += 1
                null_restaurants += 1
                null_meals.append(f"Day {day_num} {meal_key}: MISSING")
                continue
            
            total_meals += 1
            dish = meal.get("dish", "???")
            all_dishes.append(dish)
            restaurant = meal.get("restaurant")
            
            if restaurant and isinstance(restaurant, dict) and restaurant.get("name"):
                has_restaurants += 1
                rname = restaurant["name"]
                rcity = restaurant.get("city", "?")
                rdist = restaurant.get("distance_meters", 0)
                print(f"  Day {day_num} {meal_key:10s}: {dish:40s} -> {rname} ({rcity}, {rdist:.0f}m)")
            else:
                null_restaurants += 1
                null_meals.append(f"Day {day_num} {meal_key}: {dish}")
                print(f"  Day {day_num} {meal_key:10s}: {dish:40s} -> ** NULL **")
    
    unique = set(d.lower().strip() for d in all_dishes)
    dup_count = len(all_dishes) - len(unique)
    
    print(f"\n  SUMMARY: {has_restaurants}/{total_meals} restaurants | {len(unique)} unique dishes | {dup_count} duplicates | {elapsed:.1f}s")
    
    if null_meals:
        print(f"  NULL MEALS:")
        for nm in null_meals:
            print(f"    - {nm}")
    
    return {
        "destination": destination,
        "days": days,
        "diet": diet,
        "total_meals": total_meals,
        "has_restaurants": has_restaurants,
        "null_restaurants": null_restaurants,
        "unique_dishes": len(unique),
        "duplicates": dup_count,
        "time_seconds": elapsed,
        "status": resp.status_code,
    }


if __name__ == "__main__":
    print("="*70)
    print("TASTETRAIL MULTI-DESTINATION REAL ENDPOINT TEST")
    print(f"Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*70)
    
    tests = [
        ("Pune", 5, "Vegetarian"),
        ("Tokyo", 5, "No preference"),
        ("Jaipur", 3, "Vegetarian"),
        ("Paris", 3, "No preference"),
        ("Bangkok", 5, "Halal"),
        ("Reykjavik", 3, "No preference"),  # unknown destination test
    ]
    
    results = []
    for dest, days, diet in tests:
        result = test_endpoint(dest, days, diet)
        if result:
            results.append(result)
        # Add delay between tests to avoid Groq rate limits
        print(f"\n  (Waiting 15s before next test to avoid rate limits...)")
        time.sleep(15)
    
    # Final summary
    print(f"\n\n{'='*70}")
    print("FINAL SUMMARY")
    print(f"{'='*70}")
    print(f"{'Destination':<15} {'Days':>4} {'Diet':<15} {'Meals':>5} {'Rest':>5} {'Null':>5} {'Uniq':>5} {'Dups':>5} {'Time':>7}")
    print("-" * 82)
    for r in results:
        print(f"{r['destination']:<15} {r['days']:>4} {r['diet']:<15} {r['total_meals']:>5} {r['has_restaurants']:>5} {r['null_restaurants']:>5} {r['unique_dishes']:>5} {r['duplicates']:>5} {r['time_seconds']:>6.1f}s")
    
    total_meals = sum(r['total_meals'] for r in results)
    total_rest = sum(r['has_restaurants'] for r in results)
    total_null = sum(r['null_restaurants'] for r in results)
    print("-" * 82)
    print(f"{'TOTAL':<15} {'':>4} {'':>15} {total_meals:>5} {total_rest:>5} {total_null:>5}")
    print(f"\nOverall Coverage: {total_rest}/{total_meals} ({100*total_rest/max(total_meals,1):.1f}%)")
