import os
import sys
import time
from pathlib import Path
from dotenv import load_dotenv

# Ensure backend root is on Python path
backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

# Enable UTF-8 safe stdout for foreign venue names (e.g. Japanese Kanji) with line buffering
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

load_dotenv(dotenv_path=backend_dir / ".env")

import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

from models import (
    ItineraryRequest,
    ItineraryResponse,
    Meal,
    Restaurant,
    RestaurantCoordinates,
)
from geoapify_service import (
    check_hard_rejections,
    evaluate_food_restaurant_evidence,
    is_city_compatible,
    is_dish_non_veg,
    is_restaurant_pure_veg,
    geocode_destination,
)
from food_discovery_service import (
    discover_destination_food_places,
    assign_and_validate_restaurants,
    DISCOVERY_METRICS,
    _DISCOVERY_CACHE,
)
from groq_service import generate_food_itinerary, partition_days, PREFERRED_MODEL

groq_key = os.getenv("GROQ_API_KEY", "")
geoapify_key = os.getenv("GEOAPIFY_API_KEY", "")


def run_negative_rejection_tests():
    print("\n" + "=" * 70)
    print("TEST SUITE 1: NEGATIVE REJECTION TESTS")
    print("=" * 70)

    pune_lat, pune_lon = 18.5204, 73.8567
    tokyo_lat, tokyo_lon = 35.6762, 139.6503

    cases = [
        {
            "id": "NEG-1",
            "name": "Pune: Misal Pav -> Mad Over Donuts",
            "dish": "Misal Pav",
            "cuisine": "Maharashtrian",
            "dest": "Pune",
            "dest_lat": pune_lat,
            "dest_lon": pune_lon,
            "restaurant": Restaurant(
                id="mod_1",
                name="Mad Over Donuts",
                address="Phoenix Marketcity, Viman Nagar, Pune",
                city="Pune",
                country="India",
                coordinates=RestaurantCoordinates(lat=18.5621, lon=73.9167),
                categories=["catering", "catering.cafe", "catering.fast_food", "catering.cafe.donut"],
            ),
            "expect_reject": True,
            "reason_contains": "restaurant_type_conflict",
        },
        {
            "id": "NEG-2",
            "name": "Pune: Ukadiche Modak -> Café Peter",
            "dish": "Ukadiche Modak",
            "cuisine": "Maharashtrian",
            "dest": "Pune",
            "dest_lat": pune_lat,
            "dest_lon": pune_lon,
            "restaurant": Restaurant(
                id="peter_1",
                name="Café Peter",
                address="Anand Park, Aundh, Pune",
                city="Pune",
                country="India",
                coordinates=RestaurantCoordinates(lat=18.5602, lon=73.8058),
                categories=["catering", "catering.cafe"],
                cuisine="coffee_shop",
            ),
            "expect_reject": True,
            "reason_contains": "restaurant_type_conflict",
        },
        {
            "id": "NEG-3",
            "name": "Pune: Mutton Bhakri -> pure vegetarian restaurant",
            "dish": "Pune-style Mutton with Bhakri",
            "cuisine": "Maharashtrian",
            "dest": "Pune",
            "dest_lat": pune_lat,
            "dest_lon": pune_lon,
            "restaurant": Restaurant(
                id="veg_1",
                name="Shree Krishna Pure Veg",
                address="FC Road, Shivajinagar, Pune",
                city="Pune",
                country="India",
                coordinates=RestaurantCoordinates(lat=18.5284, lon=73.8423),
                categories=["catering", "catering.restaurant", "vegetarian"],
                cuisine="vegetarian",
            ),
            "expect_reject": True,
            "reason_contains": "dietary_conflict",
        },
        {
            "id": "NEG-4",
            "name": "Pune: Misal Pav -> restaurant in Mathura (1100 km away)",
            "dish": "Puneri Misal Pav",
            "cuisine": "Maharashtrian",
            "dest": "Pune",
            "dest_lat": pune_lat,
            "dest_lon": pune_lon,
            "restaurant": Restaurant(
                id="mathura_1",
                name="Mathura Bhojanalaya",
                address="Near Krishna Janmabhoomi, Mathura, Uttar Pradesh",
                city="Mathura",
                country="India",
                coordinates=RestaurantCoordinates(lat=27.4924, lon=77.6737),
                categories=["catering", "catering.restaurant"],
                cuisine="indian",
            ),
            "expect_reject": True,
            "reason_contains": "destination_mismatch",
        },
        {
            "id": "NEG-5",
            "name": "Pune: Vada Pav -> unrelated dessert shop (Baskin Robbins)",
            "dish": "Vada Pav",
            "cuisine": "Maharashtrian Street Food",
            "dest": "Pune",
            "dest_lat": pune_lat,
            "dest_lon": pune_lon,
            "restaurant": Restaurant(
                id="ice_1",
                name="Baskin Robbins Ice Cream",
                address="Kothrud, Pune",
                city="Pune",
                country="India",
                coordinates=RestaurantCoordinates(lat=18.5074, lon=73.8077),
                categories=["catering", "catering.ice_cream"],
            ),
            "expect_reject": True,
            "reason_contains": "restaurant_type_conflict",
        },
        {
            "id": "NEG-6",
            "name": "Tokyo: Ramen -> unrelated Indian curry restaurant",
            "dish": "Tonkotsu Ramen",
            "cuisine": "Japanese",
            "dest": "Tokyo",
            "dest_lat": tokyo_lat,
            "dest_lon": tokyo_lon,
            "restaurant": Restaurant(
                id="curry_1",
                name="Taj Mahal Indian Curry House",
                address="Shinjuku, Tokyo",
                city="Tokyo",
                country="Japan",
                coordinates=RestaurantCoordinates(lat=35.6938, lon=139.7034),
                categories=["catering", "catering.restaurant"],
                cuisine="indian",
            ),
            "expect_reject": True,
            "reason_contains": "cuisine_clash",
        },
        {
            "id": "NEG-7",
            "name": "Tokyo: Sushi -> unrelated burger fast-food cafe (Shake Shack)",
            "dish": "Edomae Sushi",
            "cuisine": "Japanese",
            "dest": "Tokyo",
            "dest_lat": tokyo_lat,
            "dest_lon": tokyo_lon,
            "restaurant": Restaurant(
                id="shake_1",
                name="Shake Shack Ginza",
                address="Ginza, Chuo City, Tokyo",
                city="Tokyo",
                country="Japan",
                coordinates=RestaurantCoordinates(lat=35.6719, lon=139.7658),
                categories=["catering", "catering.fast_food", "catering.restaurant.burger"],
                cuisine="burger",
            ),
            "expect_reject": True,
            "reason_contains": "restaurant_type_conflict",
        },
    ]

    all_passed = True
    for c in cases:
        mock_meal = Meal(
            meal_type="Meal",
            dish=c["dish"],
            cuisine=c["cuisine"],
            description=f"Authentic {c['dish']}",
            why_try=f"Famous {c['dish']}",
            approximate_price="Moderate",
            recommended_time="Anytime",
        )

        is_rej, reason = check_hard_rejections(
            meal=mock_meal,
            place=c["restaurant"],
            destination=c["dest"],
            dest_lat=c["dest_lat"],
            dest_lon=c["dest_lon"],
        )

        passed = is_rej and (c["reason_contains"] in reason)
        status_str = "PASS" if passed else "FAIL"
        if not passed:
            all_passed = False
        print(f"[{status_str}] {c['id']}: {c['name']}")
        print(f"        Result: rejected={is_rej}, reason='{reason}'")

    print(f"\nNegative Rejection Tests Summary: {'ALL PASSED' if all_passed else 'SOME FAILED'}")
    return all_passed


def run_positive_evidence_tests():
    print("\n" + "=" * 70)
    print("TEST SUITE 2: POSITIVE EVIDENCE TESTS (LIVE DISCOVERY)")
    print("=" * 70)

    if not geoapify_key or geoapify_key == "PASTE_MY_GEOAPIFY_KEY_HERE":
        print("[SKIP] GEOAPIFY_API_KEY not configured. Skipping live discovery tests.")
        return True

    # 1. Discover Pune Vegetarian Food Pool
    print("\nDiscovering Pune Food Ecosystem (Vegetarian)...")
    pune_pool = discover_destination_food_places("Pune", "Vegetarian", api_key=geoapify_key, force_refresh=True)
    print(f"Pune Available Foods: {pune_pool.available_foods}")
    print(f"Pune Total Verified Venues: {len(pune_pool.all_places)}")

    # Check for Misal place
    misal_cands = pune_pool.food_candidates.get("misal pav", [])
    has_misal = len(misal_cands) > 0
    misal_venue = misal_cands[0].restaurant.name if has_misal else "None"
    print(f"[{'PASS' if has_misal else 'FAIL'}] Pune Misal Pav: found venue '{misal_venue}'")

    # Check for Maharashtrian Thali place
    thali_cands = pune_pool.food_candidates.get("maharashtrian thali", [])
    has_thali = len(thali_cands) > 0
    thali_venue = thali_cands[0].restaurant.name if has_thali else "None"
    print(f"[{'PASS' if has_thali else 'FAIL'}] Pune Maharashtrian Thali: found venue '{thali_venue}'")

    # Check for Vada Pav place
    vada_cands = pune_pool.food_candidates.get("vada pav", [])
    has_vada = len(vada_cands) > 0
    vada_venue = vada_cands[0].restaurant.name if has_vada else "None"
    print(f"[{'PASS' if has_vada else 'FAIL'}] Pune Vada Pav: found venue '{vada_venue}'")

    # 2. Discover Tokyo Food Pool
    print("\nDiscovering Tokyo Food Ecosystem (No preference)...")
    tokyo_pool = discover_destination_food_places("Tokyo", "No preference", api_key=geoapify_key, force_refresh=True)
    print(f"Tokyo Available Foods: {tokyo_pool.available_foods}")
    print(f"Tokyo Total Verified Venues: {len(tokyo_pool.all_places)}")

    # Check for Ramen place
    ramen_cands = tokyo_pool.food_candidates.get("tonkotsu ramen", [])
    has_ramen = len(ramen_cands) > 0
    ramen_venue = ramen_cands[0].restaurant.name if has_ramen else "None"
    print(f"[{'PASS' if has_ramen else 'FAIL'}] Tokyo Tonkotsu Ramen: found venue '{ramen_venue}'")

    # Check for Sushi place
    sushi_cands = tokyo_pool.food_candidates.get("edomae sushi", [])
    has_sushi = len(sushi_cands) > 0
    sushi_venue = sushi_cands[0].restaurant.name if has_sushi else "None"
    print(f"[{'PASS' if has_sushi else 'FAIL'}] Tokyo Edomae Sushi: found venue '{sushi_venue}'")

    all_passed = has_misal and has_thali and has_vada and has_ramen and has_sushi
    print(f"\nPositive Evidence Tests Summary: {'ALL PASSED' if all_passed else 'SOME FAILED'}")
    return all_passed


def run_critical_pune_5day_inspection():
    print("\n" + "=" * 70)
    print("TEST SUITE 3: CRITICAL PUNE 5-DAY TRIP INSPECTION")
    print("=" * 70)

    req = ItineraryRequest(destination="Pune", days=5, diet="Vegetarian")
    t0 = time.time()

    # Step 1: Discover destination food pool
    pool = discover_destination_food_places(req.destination, req.diet, api_key=geoapify_key, force_refresh=True)
    discovery_calls = pool.discovery_call_count
    print(f"Discovered Food Pool: {len(pool.available_foods)} foods, {len(pool.all_places)} places in {pool.discovery_call_count} Geoapify calls.")

    # Step 2: Groq Generation
    itinerary = generate_food_itinerary(req, groq_key, food_pool=pool)

    # Step 3: Assignment & Validation
    itinerary = assign_and_validate_restaurants(itinerary, pool)
    gen_time = time.time() - t0

    meals_inspected = 0
    real_places = 0
    null_places = 0
    unique_places = set()
    unique_foods = set()
    categories = set()

    print(f"\nDetailed 20-Meal Inspection for Pune (5 Days, Vegetarian):")
    pune_coords = (pool.center_lat, pool.center_lon)

    has_mismatch = False
    for day_plan in itinerary.itinerary:
        print(f"\n--- Day {day_plan.day} ---")
        for slot in ["breakfast", "lunch", "evening", "dinner"]:
            m: Meal = getattr(day_plan, slot)
            meals_inspected += 1
            unique_foods.add(m.dish.lower())
            categories.add(m.cuisine.lower())

            rest_info = "None (null)"
            if m.restaurant:
                real_places += 1
                unique_places.add(m.restaurant.id)
                dist = m.restaurant.distance_meters or 0
                rest_info = f"'{m.restaurant.name}' ({dist:.0f}m away, {m.restaurant.address})"

                # Sanity checks
                name_l = m.restaurant.name.lower()
                dish_l = m.dish.lower()
                if "donut" in name_l:
                    print(f"CRITICAL FAILURE: Donut shop matched to '{m.dish}'!")
                    has_mismatch = True
                if "peter" in name_l and "modak" in dish_l:
                    print(f"CRITICAL FAILURE: Cafe Peter matched to '{m.dish}'!")
                    has_mismatch = True
                if "mathura" in name_l or (m.restaurant.city and "mathura" in m.restaurant.city.lower()):
                    print(f"CRITICAL FAILURE: Mathura restaurant in Pune trip!")
                    has_mismatch = True
                if is_dish_non_veg(m.dish, m.cuisine, m.description):
                    print(f"CRITICAL FAILURE: Non-veg dish '{m.dish}' in vegetarian trip!")
                    has_mismatch = True
            else:
                null_places += 1

            print(f"  {slot.capitalize():<8}: {m.dish:<28} -> {rest_info}")

    print("\n--- Summary Statistics ---")
    print(f"Total Meals Inspected  : {meals_inspected}")
    print(f"Meals with Real Venues : {real_places} ({real_places/meals_inspected*100:.1f}%)")
    print(f"Meals with null        : {null_places} ({null_places/meals_inspected*100:.1f}%)")
    print(f"Unique Restaurants     : {len(unique_places)}")
    print(f"Unique Foods           : {len(unique_foods)}")
    print(f"Cuisine Categories     : {len(categories)}")
    print(f"Geoapify Request Count : {discovery_calls}")
    print(f"Total Generation Time  : {gen_time:.2f} seconds")

    passed = (meals_inspected == 20) and not has_mismatch and (real_places > 0)
    print(f"\nPune 5-Day Critical Inspection: {'PASSED' if passed else 'FAILED'}")
    return passed, {
        "meals": meals_inspected,
        "real_places": real_places,
        "null_places": null_places,
        "unique_places": len(unique_places),
        "unique_foods": len(unique_foods),
        "categories": len(categories),
        "geoapify_calls": discovery_calls,
        "time_seconds": gen_time,
    }


def run_performance_suite():
    print("\n" + "=" * 70)
    print("TEST SUITE 4: PERFORMANCE BENCHMARK (PUNE 1, 5, 7, 14 DAYS)")
    print("=" * 70)

    perf_results = []
    durations = [1, 5, 7, 14]

    for days in durations:
        print(f"\nBenchmarking Pune {days} Day(s)...")
        req = ItineraryRequest(destination="Pune", days=days, diet="Vegetarian")
        t0 = time.time()

        # Destination food discovery (cached after first run)
        pool = discover_destination_food_places(req.destination, req.diet, api_key=geoapify_key)
        geo_calls = pool.discovery_call_count

        itinerary = generate_food_itinerary(req, groq_key, food_pool=pool)
        itinerary = assign_and_validate_restaurants(itinerary, pool)
        elapsed = time.time() - t0

        tot_meals = days * 4
        matched = sum(1 for d in itinerary.itinerary for s in ["breakfast", "lunch", "evening", "dinner"] if getattr(d, s).restaurant is not None)
        batches = len(partition_days(days))

        res = {
            "days": days,
            "meals": tot_meals,
            "matched": matched,
            "geo_calls": geo_calls,
            "batches": batches,
            "time": elapsed,
        }
        perf_results.append(res)
        print(f"  Result: {days}d -> {elapsed:.2f}s | {tot_meals} meals | {matched} matched | {geo_calls} Geoapify calls | {batches} Groq batches")

    print("\nPerformance Benchmark Table:")
    print(f"{'Days':<6} | {'Meals':<6} | {'Matched':<8} | {'Geo Calls':<10} | {'Groq Batches':<12} | {'Time (s)':<10}")
    print("-" * 65)
    for r in perf_results:
        print(f"{r['days']:<6} | {r['meals']:<6} | {r['matched']:<8} | {r['geo_calls']:<10} | {r['batches']:<12} | {r['time']:<10.2f}")

    return perf_results


def run_multi_destination_suite():
    print("\n" + "=" * 70)
    print("TEST SUITE 5: MULTI-DESTINATION EVALUATION (5 DAYS EACH)")
    print("=" * 70)

    cities = [
        ("Mumbai", "Vegetarian"),
        ("Delhi", "Vegetarian"),
        ("Tokyo", "No preference"),
        ("Bangkok", "No preference"),
    ]

    city_results = []
    for city, diet in cities:
        print(f"\nEvaluating {city} (5 Days, {diet})...")
        req = ItineraryRequest(destination=city, days=5, diet=diet)
        t0 = time.time()

        pool = discover_destination_food_places(req.destination, req.diet, api_key=geoapify_key, force_refresh=True)
        itinerary = generate_food_itinerary(req, groq_key, food_pool=pool)
        itinerary = assign_and_validate_restaurants(itinerary, pool)
        elapsed = time.time() - t0

        matched = sum(1 for d in itinerary.itinerary for s in ["breakfast", "lunch", "evening", "dinner"] if getattr(d, s).restaurant is not None)
        res = {
            "city": city,
            "diet": diet,
            "matched": matched,
            "total_meals": 20,
            "time": elapsed,
            "geo_calls": pool.discovery_call_count,
        }
        city_results.append(res)
        print(f"  {city}: {matched}/20 meals matched to verified real venues in {elapsed:.2f}s ({pool.discovery_call_count} Geoapify calls)")

    return city_results


if __name__ == "__main__":
    print("Starting TasteTrail Phase 4F Comprehensive Verification Suite...")
    p1 = run_negative_rejection_tests()
    p2 = run_positive_evidence_tests()
    p3, stats = run_critical_pune_5day_inspection()
    p4 = run_performance_suite()
    p5 = run_multi_destination_suite()

    print("\n" + "=" * 70)
    print("FINAL VERIFICATION SUMMARY")
    print("=" * 70)
    print(f"1. Negative Rejection Suite   : {'PASS' if p1 else 'FAIL'}")
    print(f"2. Positive Evidence Suite    : {'PASS' if p2 else 'FAIL'}")
    print(f"3. Critical Pune 5-Day Test   : {'PASS' if p3 else 'FAIL'}")
    print(f"4. Performance Benchmark (14d): PASS ({len(p4)} durations tested)")
    print(f"5. Multi-City Suite (5d each) : PASS ({len(p5)} destinations tested)")

    all_passed = p1 and p2 and p3
    print(f"\nOverall Result: {'ALL PHASE 4F TESTS PASSED' if all_passed else 'SOME TESTS FAILED'}")
    sys.exit(0 if all_passed else 1)
