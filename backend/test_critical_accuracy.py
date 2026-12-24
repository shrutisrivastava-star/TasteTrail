import logging
import os
import sys
import time
from typing import Dict, List, Any

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("tastetrail.test_critical")

from dotenv import load_dotenv
from pathlib import Path

# Load environment variables from .env
load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")

from models import Meal, Restaurant, RestaurantCoordinates, ItineraryRequest, ItineraryResponse, DayItinerary
from geoapify_service import check_hard_rejections, evaluate_food_restaurant_evidence
from diversity_service import are_dishes_duplicate, normalize_dish_name, check_dietary_compliance
from food_discovery_service import (
    discover_destination_food_places,
    resolve_food_candidates,
    assign_and_validate_restaurants,
    validate_and_repair_final_itinerary,
    DiscoveredFoodPool,
    FoodPlaceCandidate,
)
from groq_service import generate_food_itinerary


def run_negative_rejection_tests():
    logger.info("\n" + "=" * 70)
    logger.info("TEST SUITE 1: NEGATIVE REJECTION TESTS (8/8)")
    logger.info("=" * 70)

    pune_lat = 18.5204
    pune_lon = 73.8567
    tokyo_lat = 35.6762
    tokyo_lon = 139.6503

    cases = [
        {
            "id": "NEG-1",
            "name": "Pune: Misal Pav -> Mad Over Donuts",
            "meal": Meal(meal_type="Breakfast", dish="Misal Pav", cuisine="Maharashtrian", description="Spicy sprout curry", why_try="Iconic Pune breakfast", approximate_price="INR 80", recommended_time="8:30 AM"),
            "place": Restaurant(id="p1", name="Mad Over Donuts", address="FC Road, Pune", coordinates=RestaurantCoordinates(lat=18.525, lon=73.845), categories=["catering.cafe", "commercial.food_and_drink.bakery"]),
            "dest": "Pune", "lat": pune_lat, "lon": pune_lon
        },
        {
            "id": "NEG-2",
            "name": "Pune: Ukadiche Modak -> Cafe Peter",
            "meal": Meal(meal_type="Dinner", dish="Ukadiche Modak", cuisine="Maharashtrian", description="Steamed jaggery coconut dumpling", why_try="Traditional festive sweet", approximate_price="INR 120", recommended_time="8:00 PM"),
            "place": Restaurant(id="p2", name="Cafe Peter", address="Aundh, Pune", coordinates=RestaurantCoordinates(lat=18.561, lon=73.807), categories=["catering.cafe"]),
            "dest": "Pune", "lat": pune_lat, "lon": pune_lon
        },
        {
            "id": "NEG-3",
            "name": "Pune: Mutton Bhakri -> pure vegetarian restaurant",
            "meal": Meal(meal_type="Dinner", dish="Pune-style Mutton with Bhakri", cuisine="Maharashtrian", description="Slow cooked spicy mutton", why_try="Traditional spicy Maratha curry", approximate_price="INR 350", recommended_time="8:30 PM"),
            "place": Restaurant(id="p3", name="Shree Krishna Pure Veg", address="Deccan, Pune", coordinates=RestaurantCoordinates(lat=18.518, lon=73.842), categories=["catering.restaurant"]),
            "dest": "Pune", "lat": pune_lat, "lon": pune_lon
        },
        {
            "id": "NEG-4",
            "name": "Pune: Misal Pav -> restaurant in Mathura (1100 km away)",
            "meal": Meal(meal_type="Breakfast", dish="Puneri Misal Pav", cuisine="Maharashtrian", description="Spicy curry", why_try="Iconic breakfast", approximate_price="INR 90", recommended_time="9:00 AM"),
            "place": Restaurant(id="p4", name="Mathura Bhojanalaya", address="Mathura, Uttar Pradesh", coordinates=RestaurantCoordinates(lat=27.4924, lon=77.6737), categories=["catering.restaurant"]),
            "dest": "Pune", "lat": pune_lat, "lon": pune_lon
        },
        {
            "id": "NEG-5",
            "name": "Pune: Vada Pav -> ice cream shop (Baskin Robbins)",
            "meal": Meal(meal_type="Evening Snack", dish="Vada Pav", cuisine="Maharashtrian Street", description="Spiced potato fritter in bun", why_try="Famous street burger", approximate_price="INR 30", recommended_time="5:00 PM"),
            "place": Restaurant(id="p5", name="Baskin Robbins Ice Cream", address="Camp, Pune", coordinates=RestaurantCoordinates(lat=18.512, lon=73.879), categories=["catering.ice_cream"]),
            "dest": "Pune", "lat": pune_lat, "lon": pune_lon
        },
        {
            "id": "NEG-6",
            "name": "Tokyo: Ramen -> unrelated Indian curry restaurant",
            "meal": Meal(meal_type="Lunch", dish="Tonkotsu Ramen", cuisine="Japanese", description="Rich pork broth ramen", why_try="Classic Tokyo noodle soup", approximate_price="JPY 1000", recommended_time="1:00 PM"),
            "place": Restaurant(id="p6", name="Taj Mahal Indian Curry House", address="Shinjuku, Tokyo", coordinates=RestaurantCoordinates(lat=35.690, lon=139.700), categories=["catering.restaurant.indian"]),
            "dest": "Tokyo", "lat": tokyo_lat, "lon": tokyo_lon
        },
        {
            "id": "NEG-7",
            "name": "Tokyo: Sushi -> unrelated burger fast-food cafe (Shake Shack)",
            "meal": Meal(meal_type="Dinner", dish="Edomae Sushi", cuisine="Japanese", description="Fresh nigiri sushi", why_try="Traditional Tokyo style sushi", approximate_price="JPY 3500", recommended_time="7:30 PM"),
            "place": Restaurant(id="p7", name="Shake Shack Ginza", address="Ginza, Tokyo", coordinates=RestaurantCoordinates(lat=35.671, lon=139.765), categories=["catering.fast_food.burger"]),
            "dest": "Tokyo", "lat": tokyo_lat, "lon": tokyo_lon
        },
        {
            "id": "NEG-8",
            "name": "Pune: Misal Pav -> unrelated generic Western coffee cafe",
            "meal": Meal(meal_type="Breakfast", dish="Misal Pav", cuisine="Maharashtrian", description="Spicy sprout curry", why_try="Iconic breakfast", approximate_price="INR 80", recommended_time="8:30 AM"),
            "place": Restaurant(id="p8", name="Starbucks Coffee", address="Koregaon Park, Pune", coordinates=RestaurantCoordinates(lat=18.536, lon=73.893), categories=["catering.cafe"]),
            "dest": "Pune", "lat": pune_lat, "lon": pune_lon
        },
    ]

    for c in cases:
        rej, reason = check_hard_rejections(
            meal=c["meal"],
            place=c["place"],
            destination=c["dest"],
            dest_lat=c["lat"],
            dest_lon=c["lon"],
        )
        if not rej:
            # Also check evidence scoring
            score, level, _ = evaluate_food_restaurant_evidence(
                meal=c["meal"],
                place=c["place"],
                destination=c["dest"],
                dest_lat=c["lat"],
                dest_lon=c["lon"],
            )
            rej = (level == "WEAK" or score < 55.0)
            reason = f"Low evidence score: {score:.1f} ({level})"

        assert rej, f"FAILED: Negative test {c['id']} should have been rejected but was accepted!"
        logger.info(f"[PASS] {c['id']}: {c['name']} -> Correctly rejected ({reason})")

    logger.info("Negative Rejection Tests: ALL 8 PASSED\n")


def run_direct_matching_tests():
    logger.info("=" * 70)
    logger.info("TEST SUITE 2: DIRECT FOOD -> RESTAURANT MATCHING (Bug 4)")
    logger.info("=" * 70)

    # Mock DiscoveredFoodPool with specific verified venues
    guru_misal = Restaurant(id="res_misal_1", name="Guru Misal", address="Sadashiv Peth, Pune", coordinates=RestaurantCoordinates(lat=18.51, lon=73.85), categories=["catering.restaurant"])
    vada_place = Restaurant(id="res_vada_1", name="Shree Siddhivinayak Vadapav", address="Pune", coordinates=RestaurantCoordinates(lat=18.52, lon=73.84), categories=["catering.fast_food"])
    thali_place = Restaurant(id="res_thali_1", name="Kaveri Veg Thali", address="Pune", coordinates=RestaurantCoordinates(lat=18.53, lon=73.83), categories=["catering.restaurant"])

    mock_pool = DiscoveredFoodPool(
        destination="Pune",
        diet="Vegetarian",
        center_lon=73.8567,
        center_lat=18.5204,
        formatted_address="Pune, Maharashtra, India",
        food_candidates={
            "misal pav": [FoodPlaceCandidate(food_name="Misal Pav", normalized_food="misal pav", restaurant=guru_misal, evidence_level="STRONG", confidence=100.0)],
            "vada pav": [FoodPlaceCandidate(food_name="Vada Pav", normalized_food="vada pav", restaurant=vada_place, evidence_level="STRONG", confidence=95.0)],
            "maharashtrian thali": [FoodPlaceCandidate(food_name="Maharashtrian Thali", normalized_food="maharashtrian thali", restaurant=thali_place, evidence_level="STRONG", confidence=105.0)],
        },
        available_foods=["Misal Pav", "Vada Pav", "Maharashtrian Thali"]
    )

    # Priority 1: Exact match
    cands = resolve_food_candidates("Misal Pav", mock_pool)
    assert len(cands) == 1 and cands[0].restaurant.name == "Guru Misal"
    logger.info("[PASS] Exact normalized match: 'Misal Pav' -> Guru Misal")

    # Priority 2: Explicit canonical alias
    cands_alias = resolve_food_candidates("Puneri Misal", mock_pool)
    assert len(cands_alias) == 1 and cands_alias[0].restaurant.name == "Guru Misal"
    logger.info("[PASS] Explicit canonical alias: 'Puneri Misal' -> Guru Misal")

    cands_alias2 = resolve_food_candidates("Batata Vada", mock_pool)
    assert len(cands_alias2) == 1 and cands_alias2[0].restaurant.name == "Shree Siddhivinayak Vadapav"
    logger.info("[PASS] Explicit canonical alias: 'Batata Vada' -> Shree Siddhivinayak Vadapav")

    # Priority 3: Rejection of broad substring / token overlaps (No false matches!)
    cands_fail1 = resolve_food_candidates("Pav Bhaji", mock_pool)
    assert len(cands_fail1) == 0, "Failed: 'Pav Bhaji' must not match 'Misal Pav' or 'Vada Pav' just because of 'pav' token overlap!"
    logger.info("[PASS] No token overlap leak: 'Pav Bhaji' -> 0 candidates (did not false-match 'misal pav')")

    cands_fail2 = resolve_food_candidates("South Indian Thali", mock_pool)
    assert len(cands_fail2) == 0, "Failed: 'South Indian Thali' must not match 'Maharashtrian Thali' on generic 'thali' overlap!"
    logger.info("[PASS] No generic token leak: 'South Indian Thali' -> 0 candidates (did not false-match 'maharashtrian thali')")

    cands_fail3 = resolve_food_candidates("Chicken Curry", mock_pool)
    assert len(cands_fail3) == 0
    logger.info("[PASS] Unrelated dish: 'Chicken Curry' -> 0 candidates")

    logger.info("Direct Matching Tests: ALL PASSED\n")


def run_duplicate_detection_matrix():
    logger.info("=" * 70)
    logger.info("TEST SUITE 3: ROOT-VARIANT & DUPLICATE DISH DETECTION (Bug 6)")
    logger.info("=" * 70)

    pairs = [
        ("Puneri Misal", "Misal Pav", True, "Misal root/canonical collision"),
        ("Ukadiche Modak", "Modak", True, "Modak root collision"),
        ("Kanda Poha", "Poha", True, "Poha root collision"),
        ("Batata Vada", "Vada Pav", True, "Vada root/canonical collision"),
        ("Tonkotsu Ramen", "Shoyu Ramen", False, "Distinct ramen varieties - not duplicates unless canonicalized together"),
        ("Misal Pav", "Pav Bhaji", False, "Accompaniment 'pav' does not trigger duplicate"),
        ("Vada Pav", "Pav Bhaji", False, "Accompaniment 'pav' does not trigger duplicate"),
        ("Thalipeeth", "Maharashtrian Thali", False, "Distinct dishes: word boundary prevents substring match"),
        ("Kothimbir Vadi", "Alu Vadi", False, "Distinct dishes: generic preparation word 'vadi' handled"),
        ("Sabudana Khichdi", "Dal Khichdi", False, "Distinct dishes: generic preparation word 'khichdi' handled"),
        ("Chicken Tikka", "Butter Chicken", False, "Distinct dishes: ingredient 'chicken' does not trigger false match"),
        ("Puran Poli", "Ukadiche Modak", False, "Distinct traditional sweets"),
    ]

    for d1, d2, expected, desc in pairs:
        res = are_dishes_duplicate(d1, d2)
        assert res == expected, f"FAILED: are_dishes_duplicate('{d1}', '{d2}') = {res}, expected {expected} ({desc})"
        logger.info(f"[PASS] '{d1}' vs '{d2}' -> {res} (Expected: {expected}) - {desc}")

    logger.info("Duplicate Detection Tests: ALL PASSED\n")


def run_multi_destination_audit():
    logger.info("=" * 70)
    logger.info("TEST SUITE 4: MULTI-DESTINATION & MULTI-DIET VALIDATION AUDIT")
    logger.info("=" * 70)

    test_configs = [
        {"dest": "Pune", "days": 5, "diet": "Vegetarian"},
        {"dest": "Tokyo", "days": 5, "diet": "No Preference"},
        {"dest": "Jaipur", "days": 3, "diet": "Vegetarian"},
        {"dest": "Paris", "days": 3, "diet": "No Preference"},
        {"dest": "Bangkok", "days": 5, "diet": "Halal"},
    ]

    geoapify_key = os.getenv("GEOAPIFY_API_KEY")

    for cfg in test_configs:
        dest = cfg["dest"]
        days = cfg["days"]
        diet = cfg["diet"]
        total_expected_meals = days * 4

        logger.info(f"\n--- Auditing Destination: {dest} ({days} days, {diet}) ---")
        pool = discover_destination_food_places(destination=dest, diet=diet, api_key=geoapify_key)
        logger.info(f"Discovered Food Pool for {dest}: {len(pool.available_foods)} verified foods, {len(pool.all_places)} places.")

        # Construct a synthetic itinerary simulating LLM selection from pool
        synthetic_days: List[DayItinerary] = []
        pool_b = list(pool.breakfast_foods) or pool.available_foods[:4]
        pool_ld = list(pool.lunch_dinner_foods) or pool.available_foods[:6]
        pool_s = list(pool.snack_foods) or pool.available_foods[:4]

        # Ensure we have enough foods
        b_idx, ld_idx, s_idx = 0, 0, 0
        for d in range(1, days + 1):
            b_dish = pool_b[b_idx % len(pool_b)] if pool_b else "Breakfast Specialty"
            b_idx += 1
            l_dish = pool_ld[ld_idx % len(pool_ld)] if pool_ld else "Lunch Specialty"
            ld_idx += 1
            s_dish = pool_s[s_idx % len(pool_s)] if pool_s else "Snack Specialty"
            s_idx += 1
            d_dish = pool_ld[ld_idx % len(pool_ld)] if pool_ld else "Dinner Specialty"
            ld_idx += 1

            day_itinerary = DayItinerary(
                day=d,
                breakfast=Meal(meal_type="Breakfast", dish=b_dish, cuisine=f"{dest} regional", description="Delicious breakfast", why_try="Traditional morning staple", approximate_price="Budget", recommended_time="8:00 AM"),
                lunch=Meal(meal_type="Lunch", dish=l_dish, cuisine=f"{dest} regional", description="Traditional lunch", why_try="Celebrated regional staple", approximate_price="Moderate", recommended_time="1:00 PM"),
                evening=Meal(meal_type="Evening Snack", dish=s_dish, cuisine=f"{dest} street", description="Famous snack", why_try="Iconic local bite", approximate_price="Budget", recommended_time="5:00 PM"),
                dinner=Meal(meal_type="Dinner", dish=d_dish, cuisine=f"{dest} regional", description="Hearty dinner", why_try="Authentic dinner specialty", approximate_price="Moderate", recommended_time="8:30 PM"),
            )
            synthetic_days.append(day_itinerary)

        itinerary = ItineraryResponse(
            destination=dest,
            diet=diet,
            days=days,
            itinerary=synthetic_days
        )

        # Step 3: Assign and validate restaurants
        itinerary = assign_and_validate_restaurants(itinerary, pool)

        # Step 4: Validate and repair final itinerary
        itinerary = validate_and_repair_final_itinerary(itinerary, pool)

        # Audit metrics
        all_meals: List[Meal] = []
        for day in itinerary.itinerary:
            all_meals.extend([day.breakfast, day.lunch, day.evening, day.dinner])

        total_meals = len(all_meals)
        assert total_meals == total_expected_meals, f"Expected {total_expected_meals} meals, got {total_meals}"

        unique_foods_set = set()
        duplicate_foods = 0
        dish_list = [m.dish for m in all_meals]
        for i in range(len(dish_list)):
            for j in range(i + 1, len(dish_list)):
                if are_dishes_duplicate(dish_list[i], dish_list[j]):
                    duplicate_foods += 1

        restaurant_matches = sum(1 for m in all_meals if m.restaurant is not None)
        null_count = sum(1 for m in all_meals if m.restaurant is None)
        unique_restaurants = len({m.restaurant.id for m in all_meals if m.restaurant is not None})

        diet_violations = 0
        for m in all_meals:
            ok, _ = check_dietary_compliance(m, diet)
            if not ok:
                diet_violations += 1

        city_mismatches = 0
        food_place_mismatches = 0
        for m in all_meals:
            if m.restaurant:
                rej, reason = check_hard_rejections(m, m.restaurant, dest, pool.center_lat, pool.center_lon)
                if rej:
                    city_mismatches += 1
                # Verify food-place correspondence
                cands = resolve_food_candidates(m.dish, pool)
                cand_ids = [c.restaurant.id for c in cands]
                if m.restaurant.id not in cand_ids:
                    food_place_mismatches += 1

        logger.info(f"--- {dest} ({days}d, {diet}) AUDIT METRICS ---")
        logger.info(f"Total Meals Planned      : {total_meals}")
        logger.info(f"Unique Foods Count       : {len(set(dish_list))}")
        logger.info(f"Duplicate Foods Count    : {duplicate_foods}")
        logger.info(f"Restaurant Matches       : {restaurant_matches}")
        logger.info(f"Restaurant Null Count    : {null_count}")
        logger.info(f"Unique Restaurants Used  : {unique_restaurants}")
        logger.info(f"Dietary Violations       : {diet_violations}")
        logger.info(f"City Mismatches          : {city_mismatches}")
        logger.info(f"Food-Place Mismatches    : {food_place_mismatches}")

        assert duplicate_foods == 0, f"FAILED: Found {duplicate_foods} duplicate foods in {dest}!"
        assert diet_violations == 0, f"FAILED: Found {diet_violations} dietary violations in {dest}!"
        assert city_mismatches == 0, f"FAILED: Found {city_mismatches} city mismatches in {dest}!"
        assert food_place_mismatches == 0, f"FAILED: Found {food_place_mismatches} food-place mismatches in {dest}!"
        logger.info(f"[PASS] {dest} ({days}d, {diet}) Audit passed with zero duplicates and zero mismatches!")

    logger.info("\nMulti-Destination Audit: ALL 5 PASSED SUCCESSFULLY")


if __name__ == "__main__":
    t_start = time.time()
    run_negative_rejection_tests()
    run_direct_matching_tests()
    run_duplicate_detection_matrix()
    run_multi_destination_audit()
    logger.info("=" * 70)
    logger.info(f"ALL CRITICAL ACCURACY SUITES PASSED in {time.time() - t_start:.2f}s!")
    logger.info("=" * 70)
