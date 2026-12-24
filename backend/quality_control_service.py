"""
TasteTrail — Itinerary Quality Control & Validation Service
Enforces strict quality rules:
1. Trip dish uniqueness (max 1 occurrence per dish across trip)
2. Trip restaurant uniqueness (max 1 occurrence per restaurant across trip)
3. Food area frequency (max 3 occurrences per food area across 14 days)
4. Food area consecutive rule (no identical food area on consecutive days)
5. Daily cuisine diversity (avoid all 4 meals on any day having identical cuisine)
6. Strict dietary compliance
7. Scrubbing of unsupported/fabricated claims ('specializes in', 'famous for', 'pioneered', etc.)
8. Grounded Muscat food areas and candidates
"""

import re
import logging
from typing import List, Dict, Set, Optional, Tuple, Any

from models import ItineraryResponse, DayItinerary, Meal, FoodExperience, Restaurant, RestaurantCoordinates
from city_food_service import (
    CityFoodProfile,
    FoodCandidate,
    are_dishes_duplicate,
    check_dietary_compliance,
    discover_city_food_profile,
    SLOT_DEFAULT_TIMES,
)

logger = logging.getLogger("tastetrail.quality_control")

# Patterns of unsubstantiated/fabricated claims to eliminate
FABRICATED_PATTERNS = [
    (re.compile(r"\b(?:world[- ]famous|internationally renowned)\b", re.IGNORECASE), "popular"),
    (re.compile(r"\b(?:legendary institution|must-visit institution|historic institution)\b", re.IGNORECASE), "local eatery"),
    (re.compile(r"\b(?:legendary|iconic)\b", re.IGNORECASE), "noted"),
    (re.compile(r"\b(?:specializes in|specializing in)\b", re.IGNORECASE), "serves"),
    (re.compile(r"\b(?:famous for|famed for|renowned for)\b", re.IGNORECASE), "known for"),
    (re.compile(r"\b(?:pioneered the|invented the)\b", re.IGNORECASE), "features traditional"),
    (re.compile(r"\b(?:since \d{4}|est(?:ablished)?\.? \d{4})\b", re.IGNORECASE), ""),
    (re.compile(r"\b(?:undisputed king of|gold standard for)\b", re.IGNORECASE), "known spot for"),
    (re.compile(r"\b(?:best in the world|unrivaled|unmatched)\b", re.IGNORECASE), "well-regarded"),
]


def scrub_unsupported_claims(
    text: Optional[str],
    dish: str = "",
    cuisine: str = "",
    destination: str = "",
    is_food_area: bool = False,
) -> str:
    """
    Scrubs fabricated or unsubstantiated claims from descriptive text.
    Replaces hype/unverified claims with truthful, neutral phrasing.
    """
    if not text:
        if is_food_area:
            c = cuisine or destination or "local"
            return f"Explore local vendors and food stalls associated with {c} cuisine."
        return f"Popular spot discovered in {destination or 'the area'}."

    if is_food_area:
        c = cuisine or destination or "local"
        return f"Explore local vendors and food stalls associated with {c} cuisine."

    cleaned = text
    for pattern, replacement in FABRICATED_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)

    # Clean up double spaces or dangling punctuation
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    cleaned = re.sub(r"\s+,", ",", cleaned)
    cleaned = re.sub(r"\s+\.", ".", cleaned)
    return cleaned


def _is_candidate_compliant(c: FoodCandidate, diet: str) -> bool:
    """Checks dietary compliance for a FoodCandidate."""
    d_clean = (diet or "").strip().lower()
    if d_clean in ("no preference", "none", ""):
        return True
    if c.dietary_compatibility:
        compat = [d.lower() for d in c.dietary_compatibility]
        if d_clean in ("vegetarian", "vegan", "jain") and "vegetarian" not in compat:
            return False
        if d_clean == "vegan" and "vegan" not in compat:
            return False
        if d_clean == "jain" and "jain" not in compat:
            return False
        if d_clean == "halal" and "halal" not in compat:
            return False
    temp_meal = Meal(
        meal_type="Lunch",
        dish=c.display_name,
        cuisine=c.cuisine,
        description=c.description,
        why_try=c.authenticity_evidence or "Authentic dish",
        approximate_price=c.approximate_price or "₹100",
        recommended_time="12:00 PM",
    )
    compliant, _ = check_dietary_compliance(temp_meal, diet)
    return compliant


def _find_unused_replacement_candidate(
    profile: CityFoodProfile,
    used_dishes: List[str],
    slot_name: str,
    diet: str,
    exclude_cuisines: Optional[Set[str]] = None,
) -> Optional[FoodCandidate]:
    """
    Finds a compliant, unused FoodCandidate for the given slot and diet.
    """
    exclude_cuisines = exclude_cuisines or set()

    # Pass 1: Matching slot, matching diet, unused, cuisine not excluded
    for c in profile.candidates:
        if any(are_dishes_duplicate(c.display_name, prev) for prev in used_dishes):
            continue
        if c.cuisine.lower() in exclude_cuisines:
            continue
        if slot_name in c.meal_types or (slot_name in ("lunch", "dinner") and any(m in c.meal_types for m in ("lunch", "dinner"))):
            if _is_candidate_compliant(c, diet):
                return c

    # Pass 2: Matching slot, matching diet, unused (ignoring cuisine exclusion)
    for c in profile.candidates:
        if any(are_dishes_duplicate(c.display_name, prev) for prev in used_dishes):
            continue
        if slot_name in c.meal_types or (slot_name in ("lunch", "dinner") and any(m in c.meal_types for m in ("lunch", "dinner"))):
            if _is_candidate_compliant(c, diet):
                return c

    # Pass 3: Any unused candidate that complies with diet
    for c in profile.candidates:
        if any(are_dishes_duplicate(c.display_name, prev) for prev in used_dishes):
            continue
        if _is_candidate_compliant(c, diet):
            return c

    # Pass 4: Any compliant candidate whose exact normalized name is not in used_dishes
    used_lower = {d.strip().lower() for d in used_dishes}
    for c in profile.candidates:
        if c.display_name.strip().lower() not in used_lower:
            if _is_candidate_compliant(c, diet):
                return c

    return None


def validate_and_repair_itinerary(
    itinerary: ItineraryResponse,
    profile: Optional[CityFoodProfile] = None,
    pool: Optional[Any] = None,
) -> Tuple[ItineraryResponse, Dict[str, Any]]:
    """
    Performs comprehensive post-generation quality control and deterministic repairs.
    Enforces:
    1. Trip Dish Uniqueness (max 1 occurrence per dish across trip)
    2. Trip Restaurant/Venue Uniqueness (max 1 occurrence per venue across trip)
    3. Food Area Frequency (max 3 occurrences per food area across 14 days)
    4. Food Area Consecutive Rule (no same area on Day D and Day D-1)
    5. Daily Cuisine Diversity (no day where all 4 meals have identical cuisine)
    6. Strict Dietary Compliance
    7. Neutral Descriptive Text Scrubbing
    """
    from food_discovery_service import (
        DESTINATION_FOOD_AREAS,
        create_food_area_fallback,
        build_search_intent,
        calculate_experience_score,
        match_meal_to_experience,
    )

    dest = itinerary.destination
    dest_clean = dest.strip().lower()
    diet = itinerary.diet
    days_count = itinerary.days

    repairs_count = 0

    # Ensure profile exists
    if profile is None:
        try:
            profile = discover_city_food_profile(city=dest, diet=diet)
        except Exception as e:
            logger.warning(f"Could not load city food profile for {dest}: {e}")

    available_areas = DESTINATION_FOOD_AREAS.get(dest_clean, [])
    center_lat = getattr(pool, "center_lat", 0.0) if pool else 0.0
    center_lon = getattr(pool, "center_lon", 0.0) if pool else 0.0

    # -------------------------------------------------------------------------
    # RULE 1 & 6: Strict Dietary Compliance & Trip Dish Uniqueness
    # -------------------------------------------------------------------------
    used_dishes: List[str] = []
    slot_names = ["breakfast", "lunch", "evening", "dinner"]
    meal_slot_counter = 0

    for day in itinerary.itinerary:
        for slot in slot_names:
            meal: Meal = getattr(day, slot, None)
            if not meal:
                continue

            dish_name = meal.dish.strip()
            is_dup = any(are_dishes_duplicate(dish_name, prev) for prev in used_dishes)

            # Check dietary compliance
            is_compliant, _ = check_dietary_compliance(meal, diet)

            if is_dup or not is_compliant:
                # Needs replacement
                if profile:
                    repl = _find_unused_replacement_candidate(profile, used_dishes, slot, diet)
                    if repl:
                        meal.dish = repl.display_name
                        meal.cuisine = repl.cuisine
                        meal.origin_cuisine = repl.origin_cuisine or repl.cuisine
                        meal.local_relevance = repl.local_relevance or repl.authenticity_evidence
                        meal.description = repl.description
                        meal.why_try = repl.authenticity_evidence
                        meal.approximate_price = repl.approximate_price
                        meal.recommended_time = SLOT_DEFAULT_TIMES.get(slot, "12:00 PM")
                        repairs_count += 1
                        logger.info(f"QC Repair: Replaced non-compliant/duplicate dish '{dish_name}' with '{repl.display_name}'")

                        # Re-match food experience for the new dish
                        try:
                            intent = build_search_intent(meal, dest)
                            new_exp = match_meal_to_experience(
                                meal=meal,
                                pool=pool,
                                destination=dest,
                                dest_lat=center_lat,
                                dest_lon=center_lon,
                                meal_slot_index=meal_slot_counter,
                                assigned_counts={},
                                used_exp_types={},
                            )
                            if new_exp:
                                meal.food_experience = new_exp
                                meal.restaurant = new_exp.to_restaurant()
                                meal.venue_match = new_exp.venue_match
                                meal.venue_confidence = new_exp.venue_confidence
                                meal.venue_match_reason = new_exp.venue_match_reason
                                meal.fallback_type = new_exp.fallback_type
                            else:
                                meal.food_experience = None
                                meal.restaurant = None
                                meal.venue_match = False
                                meal.venue_confidence = 0.0
                                meal.venue_match_reason = "No authentic food venue or area verified for this dish"
                                meal.fallback_type = "none"
                        except Exception as rem_err:
                            logger.debug(f"QC Re-match error: {rem_err}")

            used_dishes.append(meal.dish.strip())
            meal_slot_counter += 1

    # -------------------------------------------------------------------------
    # RULE 5: Daily Cuisine Diversity
    # -------------------------------------------------------------------------
    if profile:
        for day in itinerary.itinerary:
            day_cuisines = [getattr(day, s).cuisine.lower() for s in slot_names if getattr(day, s, None) and getattr(day, s).cuisine]
            if len(day_cuisines) == 4 and len(set(day_cuisines)) == 1:
                # All 4 meals have exact same cuisine - diversify evening snack or breakfast
                target_slot = "evening"
                current_c = day_cuisines[0]
                repl = _find_unused_replacement_candidate(
                    profile, used_dishes, target_slot, diet, exclude_cuisines={current_c}
                )
                if repl:
                    m = getattr(day, target_slot)
                    m.dish = repl.display_name
                    m.cuisine = repl.cuisine
                    m.origin_cuisine = repl.origin_cuisine or repl.cuisine
                    m.local_relevance = repl.local_relevance or repl.authenticity_evidence
                    m.description = repl.description
                    m.why_try = repl.authenticity_evidence
                    m.approximate_price = repl.approximate_price
                    m.recommended_time = SLOT_DEFAULT_TIMES.get(target_slot, "05:30 PM")
                    repairs_count += 1
                    logger.info(f"QC Repair: Diversified cuisine on Day {day.day} {target_slot} to '{repl.cuisine}'")

                    try:
                        intent = build_search_intent(m, dest)
                        new_exp = match_meal_to_experience(
                            meal=m,
                            pool=pool,
                            destination=dest,
                            dest_lat=center_lat,
                            dest_lon=center_lon,
                            meal_slot_index=meal_slot_counter,
                            assigned_counts={},
                            used_exp_types={},
                        )
                        if new_exp:
                            m.food_experience = new_exp
                            m.restaurant = new_exp.to_restaurant()
                            m.venue_match = new_exp.venue_match
                            m.venue_confidence = new_exp.venue_confidence
                            m.venue_match_reason = new_exp.venue_match_reason
                            m.fallback_type = new_exp.fallback_type
                    except Exception as rem_err:
                        logger.debug(f"QC Diversity Re-match error: {rem_err}")

    # -------------------------------------------------------------------------
    # RULE 2: Trip Restaurant / Venue Uniqueness (max 1 occurrence per trip)
    # -------------------------------------------------------------------------
    used_venue_keys: Set[str] = set()
    used_venue_ids: Set[str] = set()

    meal_idx = 0
    for day in itinerary.itinerary:
        for slot in slot_names:
            meal: Meal = getattr(day, slot, None)
            if not meal:
                continue

            exp = meal.food_experience
            if exp and exp.fallback_type in ("exact_dish_match", "cuisine_match"):
                v_key = exp.name.strip().lower()
                is_venue_dup = (v_key in used_venue_keys) or (exp.id in used_venue_ids)

                if is_venue_dup:
                    # Duplicate venue! Must re-match to an unused venue or fallback to food area
                    alt_exp = None
                    if pool and getattr(pool, "all_places", None):
                        intent = build_search_intent(meal, dest)
                        for p in pool.all_places:
                            p_key = p.name.strip().lower()
                            if p_key in used_venue_keys or p.id in used_venue_ids:
                                continue
                            sc = calculate_experience_score(meal, p, intent, assigned_count=0, used_exp_types={})
                            # sc: (score, local_rel, exp_score, dist_m, ev_level, is_dish_match, is_viable, why_exp, venue_match, venue_conf, match_reason)
                            if sc[6] and sc[8]:  # is_viable and venue_match
                                alt_exp = p.model_copy(deep=True) if hasattr(p, "model_copy") else p.copy(deep=True)
                                alt_exp.venue_match = sc[8]
                                alt_exp.venue_confidence = sc[9]
                                alt_exp.venue_match_reason = sc[10]
                                alt_exp.fallback_type = "exact_dish_match" if sc[5] else "cuisine_match"
                                alt_exp.why_experience_here = scrub_unsupported_claims(sc[7], meal.dish, meal.cuisine, dest)
                                break

                    if alt_exp:
                        meal.food_experience = alt_exp
                        meal.restaurant = alt_exp.to_restaurant()
                        meal.venue_match = alt_exp.venue_match
                        meal.venue_confidence = alt_exp.venue_confidence
                        meal.venue_match_reason = alt_exp.venue_match_reason
                        meal.fallback_type = alt_exp.fallback_type
                        used_venue_keys.add(alt_exp.name.strip().lower())
                        used_venue_ids.add(alt_exp.id)
                        repairs_count += 1
                        logger.info(f"QC Repair: Reassigned duplicate venue to alternative venue '{alt_exp.name}'")
                    else:
                        # Fallback to food area
                        area_exp = create_food_area_fallback(
                            meal=meal,
                            destination=dest,
                            dest_lat=center_lat,
                            dest_lon=center_lon,
                            meal_slot_index=meal_idx,
                            intent=build_search_intent(meal, dest),
                            pool=pool,
                        )
                        if area_exp:
                            meal.food_experience = area_exp
                            meal.restaurant = area_exp.to_restaurant()
                            meal.venue_match = False
                            meal.venue_confidence = area_exp.venue_confidence
                            meal.venue_match_reason = area_exp.venue_match_reason
                            meal.fallback_type = "food_area"
                            repairs_count += 1
                            logger.info(f"QC Repair: Reassigned duplicate venue to food area '{area_exp.name}'")
                        else:
                            meal.food_experience = None
                            meal.restaurant = None
                            meal.venue_match = False
                            meal.venue_confidence = 0.0
                            meal.venue_match_reason = "No authentic food venue or area verified for this dish"
                            meal.fallback_type = "none"
                            repairs_count += 1
                else:
                    used_venue_keys.add(v_key)
                    used_venue_ids.add(exp.id)

            meal_idx += 1

    # -------------------------------------------------------------------------
    # RULE 3 & 4: Food Area Frequency (max 3 across 14d) & No Consecutive Repeats
    # -------------------------------------------------------------------------
    area_usage_count: Dict[str, int] = {}
    day_area_map: Dict[int, Set[str]] = {}

    for day in itinerary.itinerary:
        d_num = day.day
        current_day_areas = day_area_map.setdefault(d_num, set())
        for slot in slot_names:
            meal: Meal = getattr(day, slot, None)
            if not meal:
                continue

            exp = meal.food_experience
            if exp and exp.fallback_type == "food_area":
                area_name = exp.name.strip()
                prev_day_areas = day_area_map.get(d_num - 1, set())
                is_consecutive = area_name in prev_day_areas
                is_over_cap = area_usage_count.get(area_name, 0) >= 3
                is_same_day_repeat = area_name in current_day_areas

                if is_consecutive or is_over_cap or is_same_day_repeat:
                    # Find alternative area from available_areas that is not used yesterday, today, and under cap
                    alt_area = None
                    for a in available_areas:
                        cand_name = a["name"].strip()
                        if (
                            cand_name != area_name
                            and cand_name not in prev_day_areas
                            and cand_name not in current_day_areas
                            and area_usage_count.get(cand_name, 0) < 3
                        ):
                            alt_area = a
                            break

                    if alt_area:
                        exp.name = alt_area["name"]
                        exp.address = f"{alt_area['name']}, {dest.title()}"
                        exp.type = alt_area.get("type", "food_street")
                        exp.subtype = alt_area.get("subtype", "Local Food District")
                        c_name = meal.cuisine or dest
                        exp.why_experience_here = f"Explore local vendors and food stalls associated with {c_name} cuisine."
                        meal.food_experience = exp
                        meal.restaurant = exp.to_restaurant()
                        area_name = alt_area["name"].strip()
                        repairs_count += 1
                        logger.info(f"QC Repair: Swapped food area to '{area_name}' on Day {d_num} to avoid repeat/cap")
                    else:
                        # If no alternative area available, fallback to null venue
                        meal.food_experience = None
                        meal.restaurant = None
                        meal.venue_match = False
                        meal.venue_confidence = 0.0
                        meal.venue_match_reason = "No food area available without exceeding frequency or consecutive constraints"
                        meal.fallback_type = "none"
                        repairs_count += 1
                        continue

                area_usage_count[area_name] = area_usage_count.get(area_name, 0) + 1
                current_day_areas.add(area_name)

    # -------------------------------------------------------------------------
    # RULE 7: Scrub fabricated claims across all meal texts
    # -------------------------------------------------------------------------
    for day in itinerary.itinerary:
        for slot in slot_names:
            meal: Meal = getattr(day, slot, None)
            if not meal:
                continue

            meal.why_try = scrub_unsupported_claims(meal.why_try, dish=meal.dish, cuisine=meal.cuisine, destination=dest)
            meal.description = scrub_unsupported_claims(meal.description, dish=meal.dish, cuisine=meal.cuisine, destination=dest)

            if meal.food_experience:
                is_area = meal.food_experience.fallback_type == "food_area"
                meal.food_experience.why_experience_here = scrub_unsupported_claims(
                    meal.food_experience.why_experience_here,
                    dish=meal.dish,
                    cuisine=meal.cuisine,
                    destination=dest,
                    is_food_area=is_area,
                )

    # -------------------------------------------------------------------------
    # Step 8: Calculate Quality Control Metrics
    # -------------------------------------------------------------------------
    total_meals = 0
    all_dishes: List[str] = []
    venues_seen: Set[str] = set()
    areas_seen: Set[str] = set()
    exact_matches = 0
    cuisine_matches = 0
    food_area_fallbacks = 0
    null_fallbacks = 0

    venue_occurrences: Dict[str, int] = {}
    area_occurrences: Dict[str, int] = {}
    consecutive_area_repeats = 0
    last_day_areas: Set[str] = set()

    for day in itinerary.itinerary:
        current_day_areas: Set[str] = set()
        for slot in slot_names:
            meal: Meal = getattr(day, slot, None)
            if not meal:
                continue

            total_meals += 1
            all_dishes.append(meal.dish.strip().lower())

            exp = meal.food_experience
            if not exp or meal.fallback_type == "none":
                null_fallbacks += 1
            elif exp.fallback_type == "exact_dish_match":
                exact_matches += 1
                v_name = exp.name.strip().lower()
                venues_seen.add(v_name)
                venue_occurrences[v_name] = venue_occurrences.get(v_name, 0) + 1
            elif exp.fallback_type == "cuisine_match":
                cuisine_matches += 1
                v_name = exp.name.strip().lower()
                venues_seen.add(v_name)
                venue_occurrences[v_name] = venue_occurrences.get(v_name, 0) + 1
            elif exp.fallback_type == "food_area":
                food_area_fallbacks += 1
                a_name = exp.name.strip()
                areas_seen.add(a_name)
                area_occurrences[a_name] = area_occurrences.get(a_name, 0) + 1
                current_day_areas.add(a_name)
                if a_name in last_day_areas:
                    consecutive_area_repeats += 1

        last_day_areas = current_day_areas

    unique_dishes = len(set(all_dishes))
    duplicate_dishes = total_meals - unique_dishes

    duplicate_venues = sum(count - 1 for count in venue_occurrences.values() if count > 1)
    overcap_areas = sum(count - 3 for count in area_occurrences.values() if count > 3)
    duplicate_food_areas = consecutive_area_repeats + overcap_areas

    metrics = {
        "total_meals": total_meals,
        "unique_dishes": unique_dishes,
        "unique_venues": len(venues_seen),
        "unique_food_areas": len(areas_seen),
        "exact_venue_matches": exact_matches,
        "cuisine_matches": cuisine_matches,
        "food_area_fallbacks": food_area_fallbacks,
        "null_venue_fallbacks": null_fallbacks,
        "duplicate_dishes": duplicate_dishes,
        "duplicate_venues": duplicate_venues,
        "duplicate_food_areas": duplicate_food_areas,
        "validation_repairs": repairs_count,
    }

    itinerary.quality_control_metrics = metrics
    return itinerary, metrics
