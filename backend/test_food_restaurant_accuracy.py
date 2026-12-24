import sys
import os
import re
from pathlib import Path
from typing import Dict, List, Optional

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from dotenv import load_dotenv
load_dotenv(backend_dir / ".env")

from fastapi.testclient import TestClient
from main import app
from models import Meal, Restaurant, RestaurantCoordinates
from geoapify_service import (
    check_hard_rejections,
    evaluate_food_restaurant_evidence,
    extract_food_search_concepts,
)

print("==================================================")
print("PHASE 4F: VERIFIED FOOD ↔ RESTAURANT ACCURACY TESTS")
print("==================================================")

# ==================================================
# 1. NEGATIVE TESTS
# ==================================================
print("\n--- 1. RUNNING NEGATIVE TESTS (Strict Rejections) ---")

# Test 1: Pune + Misal Pav -> Mad Over Donuts
meal_misal = Meal(
    meal_type="Breakfast",
    dish="Misal Pav",
    cuisine="Maharashtrian Street Food",
    description="Spicy sprouted moth bean curry topped with farsan and onions, served with pav.",
    why_try="The quintessential fiery morning breakfast of Maharashtra.",
    approximate_price="₹100",
    recommended_time="8:30 AM"
)
rest_mod = Restaurant(
    id="mod_1",
    name="Mad Over Donuts",
    address="Phoenix Marketcity, Viman Nagar, Pune",
    city="Pune",
    coordinates=RestaurantCoordinates(lat=18.56, lon=73.91),
    categories=["catering", "catering.fast_food", "catering.fast_food.donut"],
    distance_meters=4000
)
rej1, r1 = check_hard_rejections(meal_misal, rest_mod, "Pune", 18.5204, 73.8567)
print(f"1. Misal Pav -> Mad Over Donuts: Rejected={rej1} | Reason: {r1}")
assert rej1, "FAILED: Mad Over Donuts must be rejected for Misal Pav"
assert "restaurant_type_conflict" in r1

# Test 2: Pune + Ukadiche Modak -> Cafe Peter
meal_modak = Meal(
    meal_type="Evening Snack",
    dish="Ukadiche Modak",
    cuisine="Maharashtrian Sweets",
    description="Steamed rice flour dumplings filled with grated coconut and jaggery.",
    why_try="Iconic festive delicacy of Maharashtra celebrating local craftsmanship.",
    approximate_price="₹120",
    recommended_time="5:00 PM"
)
rest_peter = Restaurant(
    id="peter_1",
    name="Café Peter",
    address="FC Road, Shivajinagar, Pune",
    city="Pune",
    coordinates=RestaurantCoordinates(lat=18.52, lon=73.84),
    categories=["catering", "catering.cafe"],
    distance_meters=2000
)
rej2, r2 = check_hard_rejections(meal_modak, rest_peter, "Pune", 18.5204, 73.8567)
print(f"2. Ukadiche Modak -> Cafe Peter: Rejected={rej2} | Reason: {r2}")
assert rej2, "FAILED: Cafe Peter must be rejected for Ukadiche Modak"
assert "restaurant_type_conflict" in r2

# Test 3: Pune + Mutton Bhakri -> Pure Vegetarian Restaurant
meal_mutton = Meal(
    meal_type="Dinner",
    dish="Pune-style Mutton with Bhakri",
    cuisine="Maharashtrian",
    description="Tender mutton cooked in dark roasted kala masala, served with jowar bhakri.",
    why_try="Hearty rustic feast showcasing authentic rural spice blends.",
    approximate_price="₹350",
    recommended_time="8:30 PM"
)
rest_pure_veg = Restaurant(
    id="veg_1",
    name="Shree Krishna Pure Veg",
    address="Deccan Gymkhana, Pune",
    city="Pune",
    coordinates=RestaurantCoordinates(lat=18.51, lon=73.84),
    categories=["catering", "catering.restaurant", "vegetarian"],
    cuisine="vegetarian",
    distance_meters=2500
)
rej3, r3 = check_hard_rejections(meal_mutton, rest_pure_veg, "Pune", 18.5204, 73.8567)
print(f"3. Mutton Bhakri -> Pure Veg Restaurant: Rejected={rej3} | Reason: {r3}")
assert rej3, "FAILED: Pure Veg Restaurant must be rejected for Mutton Bhakri"
assert "dietary_conflict" in r3

# Test 4: Pune Food -> Cross-City Restaurant in Mathura
rest_mathura = Restaurant(
    id="mathura_1",
    name="Brijwasi Mithai & Bhojanalaya",
    address="Station Road, Mathura, Uttar Pradesh",
    city="Mathura",
    coordinates=RestaurantCoordinates(lat=27.49, lon=77.67),
    categories=["catering", "catering.restaurant"],
    distance_meters=1100000
)
rej4, r4 = check_hard_rejections(meal_misal, rest_mathura, "Pune", 18.5204, 73.8567)
print(f"4. Pune Food -> Mathura Restaurant: Rejected={rej4} | Reason: {r4}")
assert rej4, "FAILED: Mathura restaurant must be rejected for Pune itinerary"
assert "destination_mismatch" in r4

# Test 5: Tokyo + Tonkotsu Ramen -> Indian Curry House
meal_ramen = Meal(
    meal_type="Lunch",
    dish="Tonkotsu Ramen",
    cuisine="Japanese",
    description="Rich pork bone broth with springy noodles and chashu.",
    why_try="The standard of Kyushu noodle culture.",
    approximate_price="¥1000",
    recommended_time="1:00 PM"
)
rest_indian_curry = Restaurant(
    id="curry_1",
    name="Taj Mahal Indian Curry House",
    address="Roppongi, Minato City, Tokyo",
    city="Tokyo",
    coordinates=RestaurantCoordinates(lat=35.66, lon=139.73),
    categories=["catering", "catering.restaurant"],
    cuisine="indian",
    distance_meters=1500
)
rej5, r5 = check_hard_rejections(meal_ramen, rest_indian_curry, "Tokyo", 35.6895, 139.6917)
print(f"5. Ramen -> Indian Curry House: Rejected={rej5} | Reason: {r5}")
assert rej5, "FAILED: Indian restaurant must be rejected for Japanese Ramen"
assert "cuisine_clash" in r5

# Test 6: Tokyo + Edomae Sushi -> Shake Shack Burger
meal_sushi = Meal(
    meal_type="Dinner",
    dish="Edomae Sushi",
    cuisine="Japanese",
    description="Fresh seasonal nigiri prepared with aged fish and seasoned sushi rice.",
    why_try="The pinnacle of Tokyo seafood craftsmanship.",
    approximate_price="¥4500",
    recommended_time="7:30 PM"
)
rest_shake_shack = Restaurant(
    id="burger_1",
    name="Shake Shack Ginza",
    address="Ginza, Chuo City, Tokyo",
    city="Tokyo",
    coordinates=RestaurantCoordinates(lat=35.67, lon=139.76),
    categories=["catering", "catering.fast_food"],
    distance_meters=2000
)
rej6, r6 = check_hard_rejections(meal_sushi, rest_shake_shack, "Tokyo", 35.6895, 139.6917)
print(f"6. Sushi -> Shake Shack Burger: Rejected={rej6} | Reason: {r6}")
assert rej6, "FAILED: Burger fast food must be rejected for Edomae Sushi"
assert "restaurant_type_conflict" in r6

print(">> ALL 6 NEGATIVE TESTS PASSED WITH STRICT HARD REJECTIONS!")

# ==================================================
# 2. POSITIVE EVIDENCE TESTS
# ==================================================
print("\n--- 2. RUNNING POSITIVE EVIDENCE TESTS ---")

# Positive Test 1: Misal Pav -> Guru Misal
rest_guru_misal = Restaurant(
    id="misal_1",
    name="Guru Misal",
    address="Pune - Satara Rd, Pune",
    city="Pune",
    coordinates=RestaurantCoordinates(lat=18.49, lon=73.86),
    categories=["catering", "catering.fast_food"],
    distance_meters=3500
)
rej_p1, _ = check_hard_rejections(meal_misal, rest_guru_misal, "Pune", 18.5204, 73.8567)
score_p1, ev_p1, exp_p1 = evaluate_food_restaurant_evidence(meal_misal, rest_guru_misal, "Pune", 18.5204, 73.8567)
print(f"Positive 1: Misal Pav -> Guru Misal | Rejected={rej_p1} | Score={score_p1:.1f} | Evidence={ev_p1}")
assert not rej_p1
assert ev_p1 == "STRONG"
assert score_p1 >= 55.0

# Positive Test 2: Mutton Bhakri -> Maratha Samrat
rest_maratha = Restaurant(
    id="maratha_1",
    name="Maratha Samrat",
    address="Kothrud, Pune",
    city="Pune",
    coordinates=RestaurantCoordinates(lat=18.50, lon=73.81),
    categories=["catering", "catering.restaurant"],
    cuisine="indian",
    distance_meters=4500
)
rej_p2, _ = check_hard_rejections(meal_mutton, rest_maratha, "Pune", 18.5204, 73.8567)
score_p2, ev_p2, exp_p2 = evaluate_food_restaurant_evidence(meal_mutton, rest_maratha, "Pune", 18.5204, 73.8567)
print(f"Positive 2: Mutton Bhakri -> Maratha Samrat | Rejected={rej_p2} | Score={score_p2:.1f} | Evidence={ev_p2}")
assert not rej_p2
assert ev_p2 in ("STRONG", "MODERATE")
assert score_p2 >= 70.0

# Positive Test 3: Modak -> Kaka Halwai
rest_halwai = Restaurant(
    id="halwai_1",
    name="Kaka Halwai Sweets & Modak",
    address="Tilak Road, Pune",
    city="Pune",
    coordinates=RestaurantCoordinates(lat=18.51, lon=73.85),
    categories=["catering", "catering.cafe"],
    distance_meters=1800
)
rej_p3, _ = check_hard_rejections(meal_modak, rest_halwai, "Pune", 18.5204, 73.8567)
score_p3, ev_p3, exp_p3 = evaluate_food_restaurant_evidence(meal_modak, rest_halwai, "Pune", 18.5204, 73.8567)
print(f"Positive 3: Modak -> Kaka Halwai | Rejected={rej_p3} | Score={score_p3:.1f} | Evidence={ev_p3}")
assert not rej_p3
assert ev_p3 == "STRONG"
assert score_p3 >= 55.0

# Positive Test 4: Tonkotsu Ramen -> Ichiran Ramen
rest_ichiran = Restaurant(
    id="ramen_1",
    name="Ichiran Ramen Shinjuku",
    address="Shinjuku City, Tokyo",
    city="Tokyo",
    coordinates=RestaurantCoordinates(lat=35.69, lon=139.70),
    categories=["catering", "catering.restaurant"],
    cuisine="ramen",
    distance_meters=1200
)
rej_p4, _ = check_hard_rejections(meal_ramen, rest_ichiran, "Tokyo", 35.6895, 139.6917)
score_p4, ev_p4, exp_p4 = evaluate_food_restaurant_evidence(meal_ramen, rest_ichiran, "Tokyo", 35.6895, 139.6917)
print(f"Positive 4: Ramen -> Ichiran Ramen | Rejected={rej_p4} | Score={score_p4:.1f} | Evidence={ev_p4}")
assert not rej_p4
assert ev_p4 == "STRONG"
assert score_p4 >= 55.0

print(">> ALL 4 POSITIVE EVIDENCE TESTS PASSED!")

# ==================================================
# 3. LIVE END-TO-END ITINERARY TESTS
# ==================================================
print("\n--- 3. RUNNING LIVE END-TO-END DESTINATION TRIP TESTS ---")
client = TestClient(app)

def inspect_itinerary(dest: str, days: int, diet: str):
    print(f"\n==================================================")
    print(f"TESTING: {dest} ({days} days, Diet: {diet})")
    print(f"==================================================")
    resp = client.post("/api/generate-itinerary", json={
        "destination": dest,
        "days": days,
        "diet": diet,
    })
    assert resp.status_code == 200, f"Failed with {resp.status_code}: {resp.text}"
    data = resp.json()
    assert len(data["itinerary"]) == days
    
    total_meals = days * 4
    matched_restaurants = 0
    null_count = 0
    
    for day in data["itinerary"]:
        d_num = day["day"]
        for slot in ["breakfast", "lunch", "evening", "dinner"]:
            m = day[slot]
            dish = m["dish"]
            cuisine = m["cuisine"]
            rest = m.get("restaurant")
            
            if rest is not None:
                matched_restaurants += 1
                r_name = rest["name"]
                r_city = rest.get("city")
                r_dist = rest.get("distance_meters")
                
                # Verify destination safety
                if r_dist is not None:
                    assert r_dist <= 25000, f"Distance violation: {r_dist}m for {r_name} in {dest}"
                
                # Verify no donut shop for savory dish
                if any(kw in dish.lower() for kw in ["misal", "bhakri", "mutton", "thali", "ramen"]):
                    assert not any(sig in r_name.lower() for sig in ["donut", "doughnut", "baskin robbins"]), (
                        f"Type violation: {dish} matched to dessert shop {r_name}"
                    )
                
                # Verify no pure veg for mutton/meat
                if any(kw in dish.lower() for kw in ["mutton", "chicken", "fish"]):
                    assert not any(sig in r_name.lower() for sig in ["pure veg", "shakahari"]), (
                        f"Diet violation: meat dish {dish} matched to veg shop {r_name}"
                    )
                
                print(f"   Day {d_num} {slot:9s}: {dish:30s} -> '{r_name}' (City: {r_city}, Dist: {r_dist}m)")
            else:
                null_count += 1
                print(f"   Day {d_num} {slot:9s}: {dish:30s} -> [No verified restaurant (safe null)]")
                
    print(f">> Result for {dest} ({days}d): {matched_restaurants}/{total_meals} meals verified, {null_count} safe nulls.")
    return data

# Test Scenario A: Pune 5-day Vegetarian
inspect_itinerary("Pune", 5, "Vegetarian")
import time
time.sleep(2.5)

# Test Scenario B: Pune 5-day Non-vegetarian
inspect_itinerary("Pune", 5, "Non-vegetarian")
time.sleep(2.5)

# Test Scenario C: Pune 5-day No preference
inspect_itinerary("Pune", 5, "No preference")
time.sleep(2.5)

# Test Scenario D: Mumbai 5-day
inspect_itinerary("Mumbai", 5, "Vegetarian")
time.sleep(2.5)

# Test Scenario E: Delhi 5-day
inspect_itinerary("Delhi", 5, "No preference")
time.sleep(2.5)

# Test Scenario F: Tokyo 5-day
inspect_itinerary("Tokyo", 5, "No preference")

print("\n==================================================")
print("ALL NEGATIVE, POSITIVE, AND LIVE SCENARIO TESTS PASSED!")
print("==================================================")
