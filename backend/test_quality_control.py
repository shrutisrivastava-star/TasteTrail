"""
TasteTrail — Food Evidence + Itinerary Quality Control Benchmark Suite
Executes end-to-end API tests across:
- Mumbai (7d, 14d) across 6 diets: Vegetarian, Non-vegetarian, Vegan, Jain, Halal, No preference
- Muscat (7d, 14d) across 6 diets: Vegetarian, Non-vegetarian, Vegan, Jain, Halal, No preference

Collects and validates quality metrics:
- total_meals
- unique_dishes
- unique_venues
- unique_food_areas
- exact_venue_matches
- cuisine_matches
- food_area_fallbacks
- null_venue_fallbacks
- duplicate_dishes (MUST BE 0)
- duplicate_venues (MUST BE 0)
- duplicate_food_areas (MUST BE 0)
- validation_repairs
- validation_failures (MUST BE 0)
"""

import sys
import io
import time
import json
from typing import List, Dict, Any

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

DESTINATIONS = ["Mumbai", "Muscat"]
DURATIONS = [7, 14]
DIETS = [
    "Vegetarian",
    "Non-vegetarian",
    "Vegan",
    "Jain",
    "Halal",
    "No preference",
]

def run_benchmarks():
    print("=" * 115)
    print("TASTETRAIL — FOOD EVIDENCE + ITINERARY QUALITY CONTROL BENCHMARK SUITE")
    print("=" * 115)

    all_results = []
    total_tests = len(DESTINATIONS) * len(DURATIONS) * len(DIETS)
    current_test = 0

    for dest in DESTINATIONS:
        for days in DURATIONS:
            for diet in DIETS:
                current_test += 1
                print(f"\n[{current_test}/{total_tests}] Testing {dest} | {days}d | {diet} ...", end=" ", flush=True)

                t0 = time.time()
                resp = client.post(
                    "/api/generate-itinerary",
                    json={"destination": dest, "days": days, "diet": diet},
                )
                elapsed = time.time() - t0

                if resp.status_code != 200:
                    print(f"FAILED (Status {resp.status_code}): {resp.text[:200]}")
                    all_results.append({
                        "destination": dest,
                        "days": days,
                        "diet": diet,
                        "status": resp.status_code,
                        "elapsed_s": round(elapsed, 2),
                        "validation_failures": 1,
                        "error": resp.text[:200],
                    })
                    continue

                data = resp.json()
                metrics = data.get("quality_control_metrics") or {}

                # Verify constraints
                dup_dishes = metrics.get("duplicate_dishes", 0)
                dup_venues = metrics.get("duplicate_venues", 0)
                dup_areas = metrics.get("duplicate_food_areas", 0)
                failures = 0
                if dup_dishes > 0:
                    failures += 1
                if dup_venues > 0:
                    failures += 1
                if dup_areas > 0:
                    failures += 1

                res_record = {
                    "destination": dest,
                    "days": days,
                    "diet": diet,
                    "total_meals": metrics.get("total_meals", days * 4),
                    "unique_dishes": metrics.get("unique_dishes", 0),
                    "unique_venues": metrics.get("unique_venues", 0),
                    "unique_food_areas": metrics.get("unique_food_areas", 0),
                    "exact_venue_matches": metrics.get("exact_venue_matches", 0),
                    "cuisine_matches": metrics.get("cuisine_matches", 0),
                    "food_area_fallbacks": metrics.get("food_area_fallbacks", 0),
                    "null_venue_fallbacks": metrics.get("null_venue_fallbacks", 0),
                    "duplicate_dishes": dup_dishes,
                    "duplicate_venues": dup_venues,
                    "duplicate_food_areas": dup_areas,
                    "validation_repairs": metrics.get("validation_repairs", 0),
                    "validation_failures": failures,
                    "elapsed_s": round(elapsed, 2),
                }
                all_results.append(res_record)
                status_str = "PASSED" if failures == 0 else f"FAILED ({failures} violations)"
                print(f"{status_str} in {elapsed:.2f}s | Meals: {res_record['total_meals']} | Dishes: {res_record['unique_dishes']} | Venues: {res_record['unique_venues']} | Areas: {res_record['unique_food_areas']} | QC Repairs: {res_record['validation_repairs']}")

    # Save results to JSON
    with open("qc_benchmark_results.json", "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    print("\nSaved benchmark results to qc_benchmark_results.json")

    # Format Markdown and ASCII Table
    print("\n" + "=" * 135)
    print("QUALITY CONTROL BENCHMARK SUMMARY TABLE")
    print("=" * 135)
    headers = [
        "Destination", "Days", "Diet", "Meals", "Dishes", "Venues", "Areas",
        "Exact", "Cuisine", "Area-FB", "Null", "Dup-Dish", "Dup-Ven", "Dup-Area", "Repairs", "Failures"
    ]
    header_fmt = "{:<12} {:<5} {:<15} {:<6} {:<7} {:<7} {:<6} {:<6} {:<8} {:<8} {:<5} {:<9} {:<8} {:<9} {:<8} {:<8}"
    print(header_fmt.format(*headers))
    print("-" * 135)

    for r in all_results:
        if "error" in r:
            print(f"{r['destination']:<12} {r['days']:<5} {r['diet']:<15} ERROR: {r['error']}")
        else:
            print(header_fmt.format(
                r["destination"],
                r["days"],
                r["diet"],
                r["total_meals"],
                r["unique_dishes"],
                r["unique_venues"],
                r["unique_food_areas"],
                r["exact_venue_matches"],
                r["cuisine_matches"],
                r["food_area_fallbacks"],
                r["null_venue_fallbacks"],
                r["duplicate_dishes"],
                r["duplicate_venues"],
                r["duplicate_food_areas"],
                r["validation_repairs"],
                r["validation_failures"],
            ))
    print("=" * 135)

if __name__ == "__main__":
    run_benchmarks()
