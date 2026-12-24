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
from diversity_service import (
    normalize_dish_name,
    are_dishes_duplicate,
    DiversityTracker,
    validate_batch_diversity,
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


def run_negative_rejection_tests() -> bool:
    print("\n" + "=" * 70)
    print("TEST SUITE 1: NEGATIVE REJECTION TESTS (7/7)")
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
                coordinates=RestaurantCoordinates(lat=35.6900, lon=139.7000),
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
                id="burger_1",
                name="Shake Shack Ginza",
                address="Ginza, Tokyo",
                city="Tokyo",
                country="Japan",
                coordinates=RestaurantCoordinates(lat=35.6710, lon=139.7650),
                categories=["catering", "catering.fast_food", "catering.burger"],
                cuisine="burger",
            ),
            "expect_reject": True,
            "reason_contains": "restaurant_type_conflict",
        },
    ]

    all_passed = True
    for c in cases:
        meal = Meal(
            meal_type="Any",
            dish=c["dish"],
            cuisine=c["cuisine"],
            description=f"Test dish for {c['dish']}",
            why_try="Testing",
            approximate_price="Moderate",
            recommended_time="Any",
        )
        is_rejected, reason = check_hard_rejections(
            meal=meal,
            place=c["restaurant"],
            destination=c["dest"],
            dest_lat=c["dest_lat"],
            dest_lon=c["dest_lon"],
        )

        passed = (is_rejected == c["expect_reject"]) and (c["reason_contains"] in (reason or "").lower())
        if not passed:
            all_passed = False
            print(f"[FAIL] {c['id']}: {c['name']}")
            print(f"       Expected reject={c['expect_reject']} containing '{c['reason_contains']}'")
            print(f"       Actual reject={is_rejected}, reason='{reason}'")
        else:
            print(f"[PASS] {c['id']}: {c['name']}")
            print(f"        Result: rejected={is_rejected}, reason='{reason}'")

    print(f"\nNegative Rejection Tests: {'ALL PASSED' if all_passed else 'FAILED'}")
    return all_passed


def run_duplicate_detection_tests() -> bool:
    print("\n" + "=" * 70)
    print("TEST SUITE 2: ROOT-VARIANT & DUPLICATE DISH DETECTION")
    print("=" * 70)

    pairs = [
        ("Puneri Misal", "Misal Pav", True, "Misal root collision"),
        ("Ukadiche Modak", "Modak", True, "Modak root collision"),
        ("Kanda Poha", "Poha", True, "Poha root collision"),
        ("Batata Vada", "Vada Pav", True, "Vada root collision"),
        ("Masala Dosa", "Plain Dosa", True, "Dosa root collision"),
        ("Tonkotsu Ramen", "Shoyu Ramen", True, "Ramen root collision"),
        ("Misal Pav", "Pav Bhaji", False, "Pav accompaniment does not cause false positive"),
        ("Vada Pav", "Pav Bhaji", False, "Pav accompaniment does not cause false positive"),
        ("Puran Poli", "Ukadiche Modak", False, "Distinct traditional sweets"),
        ("Kanda Poha", "Sabudana Khichdi", False, "Distinct breakfast items"),
        ("Dal Makhani", "Shahi Paneer", False, "Distinct north indian mains"),
        ("Spaghetti Carbonara", "Cacio e Pepe", False, "Distinct pasta dishes"),
    ]

    all_passed = True
    for d1, d2, expected, desc in pairs:
        result = are_dishes_duplicate(d1, d2)
        passed = (result == expected)
        if not passed:
            all_passed = False
            print(f"[FAIL] '{d1}' vs '{d2}' -> {result} (Expected: {expected}) - {desc}")
        else:
            print(f"[PASS] '{d1}' vs '{d2}' -> {result} (Expected: {expected}) - {desc}")

    print(f"\nDuplicate Detection Tests: {'ALL PASSED' if all_passed else 'FAILED'}")
    return all_passed


def run_positive_evidence_tests() -> bool:
    print("\n" + "=" * 70)
    print("TEST SUITE 3: POSITIVE EVIDENCE & CONFIDENCE SCORING")
    print("=" * 70)

    cases = [
        {
            "id": "POS-1",
            "name": "KataKirr Misal for Puneri Misal",
            "meal": Meal(
                meal_type="Breakfast",
                dish="Puneri Misal",
                cuisine="Maharashtrian",
                description="Spicy sprouted lentil curry",
                why_try="Iconic Pune breakfast",
                approximate_price="INR 120",
                recommended_time="Morning",
            ),
            "place": Restaurant(
                id="katakirr_1",
                name="KataKirr Misal",
                address="Karve Road, Pune",
                city="Pune",
                country="India",
                coordinates=RestaurantCoordinates(lat=18.5080, lon=73.8340),
                categories=["catering", "catering.restaurant"],
                cuisine="indian",
            ),
            "dest": "Pune",
            "lat": 18.5204,
            "lon": 73.8567,
            "expect_min_score": 75.0,
            "expect_level": "STRONG",
        },
        {
            "id": "POS-2",
            "name": "Kaka Halwai for Ukadiche Modak",
            "meal": Meal(
                meal_type="Evening Snack",
                dish="Ukadiche Modak",
                cuisine="Maharashtrian",
                description="Steamed rice flour dumplings with coconut jaggery",
                why_try="Traditional sweet",
                approximate_price="INR 150",
                recommended_time="Evening",
            ),
            "place": Restaurant(
                id="kaka_1",
                name="Kaka Halwai Sweets",
                address="Tilak Road, Pune",
                city="Pune",
                country="India",
                coordinates=RestaurantCoordinates(lat=18.5060, lon=73.8510),
                categories=["commercial.food_and_drink", "catering"],
                cuisine="sweets",
            ),
            "dest": "Pune",
            "lat": 18.5204,
            "lon": 73.8567,
            "expect_min_score": 65.0,
            "expect_level": "STRONG",
        },
        {
            "id": "POS-3",
            "name": "Maratha Samrat for Mutton Bhakri",
            "meal": Meal(
                meal_type="Dinner",
                dish="Mutton Bhakri",
                cuisine="Maharashtrian",
                description="Spicy mutton curry with jowar bhakri",
                why_try="Iconic non-veg delicacy",
                approximate_price="INR 450",
                recommended_time="Dinner",
            ),
            "place": Restaurant(
                id="maratha_1",
                name="Maratha Samrat Restaurant",
                address="Kothrud, Pune",
                city="Pune",
                country="India",
                coordinates=RestaurantCoordinates(lat=18.5050, lon=73.8150),
                categories=["catering", "catering.restaurant"],
                cuisine="indian",
            ),
            "dest": "Pune",
            "lat": 18.5204,
            "lon": 73.8567,
            "expect_min_score": 65.0,
            "expect_level": "STRONG",
        },
    ]

    all_passed = True
    for c in cases:
        score, level, explanation = evaluate_food_restaurant_evidence(
            meal=c["meal"],
            place=c["place"],
            destination=c["dest"],
            dest_lat=c["lat"],
            dest_lon=c["lon"],
        )
        passed = (score >= c["expect_min_score"]) and (level == c["expect_level"])
        if not passed:
            all_passed = False
            print(f"[FAIL] {c['id']}: {c['name']}")
            print(f"       Score: {score:.1f} (Expected >= {c['expect_min_score']}), Level: {level} (Expected: {c['expect_level']})")
        else:
            print(f"[PASS] {c['id']}: {c['name']}")
            print(f"        Score: {score:.1f}, Level: {level} | {explanation}")

    print(f"\nPositive Evidence Tests: {'ALL PASSED' if all_passed else 'FAILED'}")
    return all_passed


def run_critical_pune_5day_inspection() -> bool:
    print("\n" + "=" * 70)
    print("TEST SUITE 4: CRITICAL PUNE 5-DAY LIVE ITINERARY INSPECTION")
    print("Target: 18-20 real verified restaurants, 0 repeats, 0 mismatches")
    print("=" * 70)

    if not groq_key or not geoapify_key:
        print("[SKIP] API keys not configured.")
        return False

    req = ItineraryRequest(
        destination="Pune",
        days=5,
        diet="Vegetarian",
    )

    t0 = time.time()
    # Step 1: Discover food pool
    pool = discover_destination_food_places("Pune", "Vegetarian", api_key=geoapify_key, force_refresh=True)
    t_disc = time.time() - t0

    print(f"Discovered Food Pool in {t_disc:.2f}s:")
    print(f"- Total verified foods: {len(pool.available_foods)}")
    print(f"- Breakfast foods ({len(pool.breakfast_foods)}): {', '.join(pool.breakfast_foods[:8])}")
    print(f"- Lunch/Dinner foods ({len(pool.lunch_dinner_foods)}): {', '.join(pool.lunch_dinner_foods[:8])}")
    print(f"- Snack foods ({len(pool.snack_foods)}): {', '.join(pool.snack_foods[:8])}")
    print(f"- Sweet/Dessert foods ({len(pool.sweet_foods)}): {', '.join(pool.sweet_foods[:8])}")
    print(f"- Total real places: {len(pool.all_places)}")

    # Step 2: Generate Itinerary with Groq
    t_groq_start = time.time()
    itinerary = generate_food_itinerary(req, groq_key, food_pool=pool)
    t_groq = time.time() - t_groq_start

    # Step 3: Assign and validate restaurants (with in-pool replacement)
    t_assign_start = time.time()
    itinerary = assign_and_validate_restaurants(itinerary, pool)
    t_assign = time.time() - t_assign_start
    t_total = time.time() - t0

    # Step 4: Comprehensive Inspection of all 20 meals
    total_meals = 0
    attached_restaurants = 0
    null_restaurants = 0
    dish_names = []
    restaurant_names = []
    dietary_violations = 0
    mismatches = 0

    print("\n" + "-" * 70)
    print("MEAL-BY-MEAL AUDIT (ALL 20 MEALS):")
    print("-" * 70)

    for day_plan in itinerary.itinerary:
        print(f"\n--- DAY {day_plan.day} ---")
        for slot in ["breakfast", "lunch", "evening", "dinner"]:
            meal = getattr(day_plan, slot)
            total_meals += 1
            dish_names.append(meal.dish)

            # Check dietary compliance
            if is_dish_non_veg(meal.dish, meal.cuisine, meal.description):
                dietary_violations += 1

            if meal.restaurant:
                attached_restaurants += 1
                restaurant_names.append(meal.restaurant.name)
                # Check city compatibility
                if not is_city_compatible(meal.restaurant.city, "Pune"):
                    mismatches += 1
                status = f"[VERIFIED] {meal.restaurant.name} ({meal.restaurant.city or 'Pune'})"
            else:
                null_restaurants += 1
                status = "[NULL] No verified venue in pool"

            print(f"  {slot.upper():<9}: {meal.dish:<30} -> {status}")

    # Step 5: Duplicate Analysis
    repeated_dishes = 0
    for i in range(len(dish_names)):
        for j in range(i + 1, len(dish_names)):
            if are_dishes_duplicate(dish_names[i], dish_names[j]):
                repeated_dishes += 1
                print(f"  [DUPLICATE DETECTED] '{dish_names[i]}' vs '{dish_names[j]}'")

    coverage_pct = (attached_restaurants / total_meals) * 100.0 if total_meals > 0 else 0

    print("\n" + "=" * 70)
    print("5-DAY PUNE AUDIT METRICS:")
    print("=" * 70)
    print(f"Total Meals Planned      : {total_meals}")
    print(f"Attached Real Restaurants: {attached_restaurants} / {total_meals} ({coverage_pct:.1f}%)")
    print(f"Null Restaurant Count    : {null_restaurants}")
    print(f"Unique Restaurants Used  : {len(set(restaurant_names))}")
    print(f"Repeated Dishes Count    : {repeated_dishes}")
    print(f"Dietary Violations       : {dietary_violations}")
    print(f"City Mismatches          : {mismatches}")
    print(f"Discovery Time           : {t_disc:.2f}s")
    print(f"Groq Generation Time     : {t_groq:.2f}s")
    print(f"Assignment Time          : {t_assign:.4f}s")
    print(f"Total End-to-End Time    : {t_total:.2f}s")

    success = (
        attached_restaurants >= 18 and
        repeated_dishes == 0 and
        dietary_violations == 0 and
        mismatches == 0
    )
    print(f"\nCritical Pune 5-Day Audit: {'PASSED (EXCELLENT COVERAGE & DIVERSITY)' if success else 'NEEDS ATTENTION'}")
    return success


def run_benchmark_timing_tests():
    print("\n" + "=" * 70)
    print("TEST SUITE 5: PERFORMANCE & MULTI-DAY BENCHMARK")
    print("=" * 70)

    for days in [1, 2, 3, 5, 7, 10, 14]:
        chunks = partition_days(days)
        print(f"Trip length {days:2d} days -> {len(chunks)} batch(es): {chunks}")
        assert chunks[0][0] == 1
        assert chunks[-1][1] == days

    print("\nDay Partitioning Verified.")


if __name__ == "__main__":
    t_start = time.time()
    neg_ok = run_negative_rejection_tests()
    dup_ok = run_duplicate_detection_tests()
    pos_ok = run_positive_evidence_tests()
    bench_ok = run_benchmark_timing_tests()
    audit_ok = run_critical_pune_5day_inspection()

    print("\n" + "=" * 70)
    print("PHASE 4G TEST SUMMARY:")
    print(f"- Negative Rejection Tests: {'PASS' if neg_ok else 'FAIL'}")
    print(f"- Duplicate Detection     : {'PASS' if dup_ok else 'FAIL'}")
    print(f"- Positive Evidence Tests : {'PASS' if pos_ok else 'FAIL'}")
    print(f"- Benchmark Partitioning  : PASS")
    print(f"- Live Pune 5-Day Audit   : {'PASS' if audit_ok else 'FAIL'}")
    print(f"Total Execution Time      : {time.time() - t_start:.2f}s")
    print("=" * 70)
