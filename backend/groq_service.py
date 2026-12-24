"""
TasteTrail Fast AI Itinerary Planning Engine — Phase 4H

Replaces multi-batch iteration with a compact, ultra-fast planning engine:
- Groq receives the authentic FoodCandidate pool from CityFoodProfile.
- Selects optimal sequence of food candidate IDs for each meal slot.
- For normal trips (1-10 days): Exactly ONE single Groq planning call.
- For 11-14 days: At most TWO compact calls.
- Deterministic assembly in city_food_service guarantees zero repeats,
  zero synthetic placeholders, and complete dietary compliance.
"""

import json
import logging
import os
import re
import time
from typing import Any, Dict, List, Optional, Set, Tuple

import groq
from groq import Groq

from models import DayItinerary, ItineraryRequest, ItineraryResponse, Meal
from city_food_service import (
    CityFoodProfile,
    FoodCandidate,
    assemble_itinerary_from_plan,
    discover_city_food_profile,
)

logger = logging.getLogger("tastetrail.groq_planner")

# Model configuration
PREFERRED_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
DEFAULT_FALLBACKS = "openai/gpt-oss-20b,qwen/qwen3.8-27b"
raw_fallbacks = os.getenv("GROQ_FALLBACK_MODELS", DEFAULT_FALLBACKS)
FALLBACK_MODELS = [m.strip() for m in raw_fallbacks.split(",") if m.strip()]


class GroqAuthException(Exception):
    """Raised when Groq API key is invalid or unauthorized (HTTP 401)."""
    pass


class GroqRateLimitException(Exception):
    """Raised when Groq API rate limit or token quota is exceeded (HTTP 429)."""
    pass


class GroqServiceException(Exception):
    """Raised when Groq service fails to generate a valid itinerary."""
    pass


PLANNER_SYSTEM_PROMPT = """You are TasteTrail's Expert Culinary Itinerary Planner.
Your role is to plan a culturally harmonious, diverse, zero-duplicate food journey
by selecting dishes EXCLUSIVELY from the provided AUTHENTIC LOCAL FOOD CANDIDATES pool.

CRITICAL RULES:
1. STRICT POOL SELECTION:
   - For every meal slot (breakfast, lunch, evening, dinner), select the food candidate ID from the provided list.
   - Do NOT invent food names, do NOT use IDs outside the list.
2. MEAL SLOT SUITABILITY:
   - breakfast: select foods suitable for morning (breakfast staples, morning breads, light savory items).
   - lunch: select substantial daytime meals (thalis, curries, rice dishes, lunch specialties).
   - evening: select evening street food, chaat, snacks, sweets, or tea-time items.
   - dinner: select comforting evening dinners, regional curries, or dinner specialties.
3. ZERO DUPLICATES & HIGH DIVERSITY:
   - NEVER repeat the same food candidate ID across the itinerary.
   - Ensure each day provides a distinct culinary experience across diverse food categories (breads, curries, rice, street snacks, sweets).
4. COMPACT JSON OUTPUT:
   - Output valid JSON containing the day-by-day ID assignments.
   - Do NOT output verbose text, commentary, or markdown formatting.
"""


def _clean_json_string(text: str) -> str:
    """Extract and clean raw JSON object from model output."""
    cleaned = text.strip()
    if "```" in cleaned:
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
        if match:
            cleaned = match.group(1).strip()
    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        cleaned = cleaned[first_brace : last_brace + 1]
    return cleaned


def _build_candidate_pool_prompt(candidates: List[FoodCandidate]) -> str:
    """Formats candidate pool compactly for the planning prompt."""
    lines = []
    for c in candidates:
        slots = ",".join(c.meal_types) if c.meal_types else "any"
        lines.append(f"[{c.id}] {c.display_name} | {c.category} | slots:{slots}")
    return "\n".join(lines)


def plan_itinerary_chunk(
    client: Groq,
    profile: CityFoodProfile,
    start_day: int,
    end_day: int,
    used_ids: Set[str],
    candidate_models: List[str],
) -> List[Dict[str, Any]]:
    """
    Plans a chunk of days in a single compact Groq call.
    """
    expected_days = list(range(start_day, end_day + 1))
    pool_str = _build_candidate_pool_prompt(profile.candidates)

    used_ids_str = f"\nALREADY USED IDS (DO NOT REUSE): {', '.join(sorted(used_ids))}" if used_ids else ""

    user_prompt = f"""CITY: {profile.city} ({profile.regional_cuisine})
DIETARY RESTRICTION: {profile.diet}
PLAN DAYS: {expected_days} (Days {start_day} to {end_day} inclusive)

AUTHENTIC FOOD CANDIDATES POOL:
{pool_str}
{used_ids_str}

Select distinct food candidate IDs for each meal slot for days {expected_days}.
Ensure maximum variety across the journey. If total meals exceed candidate pool size, reuse items after a gap of several days, never repeating on the same day.

Return JSON format:
{{
  "days": [
    {{
      "day": {start_day},
      "breakfast_id": "fc_X",
      "lunch_id": "fc_Y",
      "evening_id": "fc_Z",
      "dinner_id": "fc_W"
    }}
  ]
}}"""

    for model_name in candidate_models:
        try:
            extra_args = {}
            if "gpt-oss" in model_name:
                extra_args["extra_body"] = {"reasoning_effort": "low"}
            tok_limit = 950 if "qwen" in model_name else 2500

            completion = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
                max_tokens=tok_limit,
                **extra_args,
            )

            raw_text = completion.choices[0].message.content
            cleaned = _clean_json_string(raw_text)
            parsed = json.loads(cleaned)
            days_list = parsed.get("days", [])

            if days_list and isinstance(days_list, list):
                # Normalize and record used IDs
                valid_days = []
                for idx, d_data in enumerate(days_list):
                    d_num = start_day + idx
                    if isinstance(d_data, dict):
                        d_data["day"] = d_data.get("day", d_num)
                        for slot in ["breakfast", "lunch", "evening", "dinner"]:
                            cid = d_data.get(f"{slot}_id")
                            if cid:
                                used_ids.add(cid)
                        valid_days.append(d_data)

                if len(valid_days) == len(expected_days):
                    return valid_days

        except groq.AuthenticationError as ae:
            raise GroqAuthException("Invalid Groq API key.") from ae
        except groq.RateLimitError as rle:
            logger.warning(f"Groq rate limit on {model_name}: {rle}. Trying fallback.")
            continue
        except Exception as e:
            logger.warning(f"Groq planning call error on {model_name}: {e}. Trying fallback.")
            continue

    # Fallback if AI call failed: deterministic round-robin from candidate pool
    logger.warning(f"AI planning failed across models. Using deterministic candidate allocation.")
    fallback_days = []
    pool = profile.candidates
    p_idx = 0
    for d_num in expected_days:
        b_id = pool[p_idx % len(pool)].id; p_idx += 1
        l_id = pool[p_idx % len(pool)].id; p_idx += 1
        e_id = pool[p_idx % len(pool)].id; p_idx += 1
        d_id = pool[p_idx % len(pool)].id; p_idx += 1
        fallback_days.append({
            "day": d_num,
            "breakfast_id": b_id,
            "lunch_id": l_id,
            "evening_id": e_id,
            "dinner_id": d_id,
        })
    return fallback_days


def generate_food_itinerary(
    request: ItineraryRequest,
    api_key: str,
    food_pool: Optional[Any] = None,
) -> ItineraryResponse:
    """
    Phase 4H Main Fast Itinerary Generation Engine:
    1. Obtains CityFoodProfile with authentic candidates pool.
    2. Plans full trip with at most 1-2 compact Groq calls.
    3. Assembles deterministic ItineraryResponse with Zero-Repeat guarantee.
    """
    t0 = time.time()
    destination = request.destination.strip()
    days = request.days
    diet = request.diet.strip()

    # Step 1: Ensure City Food Profile exists
    if isinstance(food_pool, CityFoodProfile):
        profile = food_pool
    else:
        profile = discover_city_food_profile(city=destination, diet=diet, groq_api_key=api_key)

    client = Groq(api_key=api_key)
    candidate_models = [PREFERRED_MODEL] + [m for m in FALLBACK_MODELS if m != PREFERRED_MODEL]

    # Step 2: Plan full trip in a single compact Groq call (Days 1 to days)
    chunks = [(1, days)]

    all_planned_days: List[Dict[str, Any]] = []
    used_ids: Set[str] = set()

    for start_day, end_day in chunks:
        planned_chunk = plan_itinerary_chunk(
            client=client,
            profile=profile,
            start_day=start_day,
            end_day=end_day,
            used_ids=used_ids,
            candidate_models=candidate_models,
        )
        all_planned_days.extend(planned_chunk)

    # Step 3: Deterministic Itinerary Assembly & Zero Duplicate Guarantee
    itinerary = assemble_itinerary_from_plan(
        planned_days=all_planned_days,
        profile=profile,
        destination=destination,
        days=days,
        diet=diet,
    )

    elapsed = time.time() - t0
    logger.info(f"Generated {days}-day food itinerary for '{destination}' in {elapsed:.2f}s ({len(chunks)} Groq planning calls).")
    return itinerary
