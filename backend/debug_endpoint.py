"""
Debug script v2: Call the REAL endpoint and print per-meal restaurant audit.
Encoding-safe. Writes to UTF-8 file to avoid console codec issues.
"""
import requests
import json
import sys
import time
import io

# Force stdout to UTF-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = "http://127.0.0.1:8000"

def test_endpoint(destination, days, diet, report_lines):
    payload = {
        "destination": destination,
        "days": days,
        "diet": diet,
    }
    report_lines.append(f"\n{'='*70}")
    report_lines.append(f"REQUEST: {destination} | {days} days | {diet}")
    report_lines.append(f"{'='*70}")
    
    start = time.time()
    try:
        resp = requests.post(f"{BASE}/api/generate-itinerary", json=payload, timeout=180)
    except Exception as e:
        report_lines.append(f"ERROR: {e}")
        return None
    elapsed = time.time() - start
    
    report_lines.append(f"STATUS: {resp.status_code} | TIME: {elapsed:.2f}s")
    
    if resp.status_code != 200:
        report_lines.append(f"ERROR BODY: {resp.text[:500]}")
        return None
    
    data = resp.json()
    
    # Save full JSON for inspection
    fname = f"debug_response_{destination.lower().replace(' ','_')}_{days}d_{diet.lower().replace(' ','_')}.json"
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    report_lines.append(f"Full JSON saved to: {fname}")
    
    # Per-meal audit
    total_meals = 0
    null_restaurants = 0
    has_restaurants = 0
    
    itinerary = data.get("itinerary", [])
    for day_obj in itinerary:
        day_num = day_obj.get("day", "?")
        for meal_key in ["breakfast", "lunch", "evening", "dinner"]:
            meal = day_obj.get(meal_key)
            if not meal:
                report_lines.append(f"  Day {day_num} {meal_key}: MISSING MEAL OBJECT")
                total_meals += 1
                null_restaurants += 1
                continue
            
            total_meals += 1
            dish = meal.get("dish", "???")
            cuisine = meal.get("cuisine", "???")
            restaurant = meal.get("restaurant")
            
            if restaurant and isinstance(restaurant, dict) and restaurant.get("name"):
                has_restaurants += 1
                r_name = restaurant.get("name", "???")
                r_city = restaurant.get("city", "N/A")
                r_cuisine = restaurant.get("cuisine", "N/A")
                r_dist = restaurant.get("distance_meters")
                dist_str = f"{r_dist:.0f}m" if r_dist else "?"
                report_lines.append(
                    f"  Day {day_num} {meal_key:10s}: {dish:40s} -> OK {r_name} ({r_city}, {dist_str})"
                )
            else:
                null_restaurants += 1
                report_lines.append(
                    f"  Day {day_num} {meal_key:10s}: {dish:40s} -> NULL (restaurant={repr(restaurant)})"
                )
    
    report_lines.append(f"\n--- MEAL AUDIT SUMMARY ---")
    report_lines.append(f"Total meals: {total_meals}")
    report_lines.append(f"With restaurant: {has_restaurants}")
    report_lines.append(f"NULL restaurant: {null_restaurants}")
    report_lines.append(f"Coverage: {has_restaurants}/{total_meals} ({100*has_restaurants/max(total_meals,1):.1f}%)")
    
    # Check for duplicate dishes
    all_dishes = []
    for day_obj in itinerary:
        for meal_key in ["breakfast", "lunch", "evening", "dinner"]:
            meal = day_obj.get(meal_key)
            if meal and meal.get("dish"):
                all_dishes.append(meal["dish"])
    
    unique_dishes = set(d.lower().strip() for d in all_dishes)
    if len(unique_dishes) < len(all_dishes):
        report_lines.append(f"\nWARNING: DUPLICATE DISHES DETECTED: {len(all_dishes)} total, {len(unique_dishes)} unique")
        from collections import Counter
        counts = Counter(d.lower().strip() for d in all_dishes)
        for dish, count in counts.items():
            if count > 1:
                report_lines.append(f"  {dish} x {count}")
    else:
        report_lines.append(f"\nAll {len(all_dishes)} dishes are unique")
    
    return data

if __name__ == "__main__":
    report = []
    report.append("="*70)
    report.append("TASTETRAIL REAL ENDPOINT DEBUG REPORT")
    report.append(f"Generated at: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("="*70)
    
    # Test 1: Pune 5d Vegetarian (the reported failing case)
    test_endpoint("Pune", 5, "Vegetarian", report)
    
    # Write report
    report_text = "\n".join(report)
    with open("debug_report.txt", "w", encoding="utf-8") as f:
        f.write(report_text)
    
    print(report_text)
    print("\nReport saved to debug_report.txt")
