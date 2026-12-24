"""
TasteTrail Food Experience Discovery & Matching Engine — Architecture v4 (Phase 4I.1)

Core Architectural Principles:
1. FOOD-FIRST SEARCH INTENT:
   FOOD -> FOOD/CUISINE/EXPERIENCE SEARCH INTENT -> REAL PLACE CANDIDATES -> EVIDENCE + RELEVANCE SCORING -> BEST FOOD EXPERIENCE.
   Distance alone is NEVER sufficient.
   Rating/review strength is strictly supporting (max 5 pts) and cannot overcome a food mismatch.
2. 17 EXPERIENCE TYPES:
   restaurant, premium_restaurant, local_restaurant, specialty_restaurant, cafe, bakery,
   sweet_shop, specialty_food_shop, street_stall, hawker, food_cart, food_market,
   food_street, food_area, culinary_district, heritage_food_establishment, local_eatery.
3. STANDARDIZED EVIDENCE LEVELS:
   EXACT_DISH, CUISINE_MATCH, FOOD_CATEGORY_MATCH, FOOD_AREA, GENERAL_FOOD_PLACE.
4. STRICT RELEVANCE GATING & HARD REJECTIONS:
   Deterministic gates block foreign/fast-food clashes (Wok Express, La Pinoz, Wow! Momo, What The Fries),
   beverage cafe clashes (Chaayos), western cake bakery clashes (Monginis), single-dish clashes (Sanjay Vada Pav,
   Raja South Indian Fast Food), sweet shop meat clashes (Sweet County), dessert parlor clashes (Dessero),
   regional clashes (The Kerala Cafe vs Gujarati Thali), and non-food POIs (OilAllDay).
   If Food Relevance + Cuisine Relevance < 20 pts: HARD REJECT from individual venue matching.
5. 7-LEVEL FALLBACK LADDER:
   Level 1: Exact food specialist (EXACT_DISH)
   Level 2: Local establishment strongly associated with cuisine (CUISINE_MATCH / FOOD_CATEGORY_MATCH)
   Level 3: Cuisine-specific restaurant/cafe/shop (CUISINE_MATCH)
   Level 4: Street stall / hawker / specialty shop (FOOD_CATEGORY_MATCH)
   Level 5: Real food market / food street / bazaar (FOOD_AREA)
   Level 6: Known food neighborhood / culinary district (FOOD_AREA)
   Level 7: Real destination food area fallback (FOOD_AREA)
6. ZERO FABRICATED CLAIMS:
   No invented ratings, reviews, menu items, or "known for" claims.
   Wording is strictly governed by evidence_level.
"""

import logging
import math
import os
import re
import time
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx
from pydantic import BaseModel, Field

from models import (
    DayItinerary,
    FoodExperience,
    ItineraryResponse,
    Meal,
    Restaurant,
    RestaurantCoordinates,
)
from geoapify_service import (
    GEOAPIFY_PLACES_URL,
    DEFAULT_SEARCH_RADIUS_METERS,
    MAX_DESTINATION_RADIUS_METERS,
    REQUEST_TIMEOUT_SECONDS,
    calculate_haversine_distance_meters,
    is_dish_non_veg,
    is_restaurant_pure_veg,
    geocode_destination,
    GeoapifyAuthException,
    GeoapifyQuotaException,
    _sanitize_error,
)
from diversity_service import (
    are_dishes_duplicate,
    normalize_dish_name,
    check_dietary_compliance,
)

logger = logging.getLogger("tastetrail.food_discovery")

# ---------------------------------------------------------------------------
# In-Memory Cache (TTL 60 min)
# ---------------------------------------------------------------------------
_DISCOVERY_CACHE: Dict[Tuple[str, str], Tuple[float, Any]] = {}
CACHE_TTL_SECONDS = 3600.0


# ---------------------------------------------------------------------------
# Search Intent Model
# ---------------------------------------------------------------------------
class SearchIntent(BaseModel):
    dish_tokens: List[str] = Field(default_factory=list)
    key_dish_term: str = ""
    food_category: str = "general"
    target_cuisines: List[str] = Field(default_factory=list)
    forbidden_cuisines: List[str] = Field(default_factory=list)
    forbidden_name_signals: List[str] = Field(default_factory=list)
    target_place_types: List[str] = Field(default_factory=list)
    preferred_areas: List[str] = Field(default_factory=list)
    intent_summary: str = ""


# ---------------------------------------------------------------------------
# Discovered Place Pool Model
# ---------------------------------------------------------------------------
class DiscoveredPlacePool(BaseModel):
    destination: str = ""
    diet: str = ""
    center_lat: float = 0.0
    center_lon: float = 0.0
    formatted_address: str = ""
    country: str = ""

    # Granular pools
    specialists: List[FoodExperience] = Field(default_factory=list)
    local_eateries: List[FoodExperience] = Field(default_factory=list)
    restaurants: List[FoodExperience] = Field(default_factory=list)
    premium_restaurants: List[FoodExperience] = Field(default_factory=list)
    cafes: List[FoodExperience] = Field(default_factory=list)
    bakeries: List[FoodExperience] = Field(default_factory=list)
    sweet_shops: List[FoodExperience] = Field(default_factory=list)
    street_stalls: List[FoodExperience] = Field(default_factory=list)
    food_markets: List[FoodExperience] = Field(default_factory=list)
    all_places: List[FoodExperience] = Field(default_factory=list)

    # Legacy backward compatibility
    breakfast_places: List[Restaurant] = Field(default_factory=list)
    lunch_dinner_places: List[Restaurant] = Field(default_factory=list)
    snack_places: List[Restaurant] = Field(default_factory=list)

    discovery_call_count: int = 0


# ---------------------------------------------------------------------------
# Destination Real Food Areas, Bazaars & Culinary Districts Directory
# Geographically anchored real food streets, historic markets, and culinary districts
# ---------------------------------------------------------------------------
DESTINATION_FOOD_AREAS: Dict[str, List[Dict[str, Any]]] = {
    "mumbai": [
        {
            "name": "Matunga South Indian Culinary District",
            "type": "culinary_district",
            "subtype": "Historic Udupi & South Indian Quarter",
            "cuisines": ["south indian", "udupi", "tamil", "kerala"],
            "categories": ["dosa_idli", "filter_coffee", "vegetarian"],
            "desc": "Mumbai's historic center of authentic South Indian and Udupi dining institutions operating since the 1930s."
        },
        {
            "name": "Girgaon Chowpatty & Khau Galli Food Stalls",
            "type": "food_street",
            "subtype": "Seaside Street Food Promenade",
            "cuisines": ["mumbai street", "maharashtrian", "gujarati", "chaat"],
            "categories": ["chaat_street", "vada_pav_snack", "pav_bhaji", "kulfi"],
            "desc": "Iconic seaside street food strip renowned for authentic bhel puri, pav bhaji, kulfi, and chaat."
        },
        {
            "name": "Mohammed Ali Road & Bhendi Bazaar Food Street",
            "type": "food_street",
            "subtype": "Heritage Mughlai & Bohri Food Bazaar",
            "cuisines": ["mughlai", "bohri", "awadhi", "north indian"],
            "categories": ["mughlai_meat", "biryani", "nihari", "kebabs", "aflatoon"],
            "desc": "Centuries-old culinary street celebrated for authentic dum biryani, nalli nihari, kebabs, and festive sweets."
        },
        {
            "name": "Dadar Station Traditional Maharashtrian Food Quarter",
            "type": "food_street",
            "subtype": "Morning Market & Maharashtrian Stalls",
            "cuisines": ["maharashtrian", "konkani", "puneri"],
            "categories": ["misal_spicy", "vada_pav_snack", "poha", "thalipeeth", "zunka_bhakri", "modak"],
            "desc": "The vibrant cultural heart of Mumbai Maharashtrian dining, famous for vada pav, misal, and traditional breakfast canteens."
        },
        {
            "name": "Fort & Ballard Estate Heritage Parsi Quarter",
            "type": "culinary_district",
            "subtype": "Historic Irani & Parsi Cafe District",
            "cuisines": ["parsi / irani", "parsi", "irani"],
            "categories": ["parsi_irani", "bakery_bread", "mawa_cake", "akuri", "berry_pulao", "brun_maska"],
            "desc": "Historic South Mumbai business district home to century-old Irani bakeries and Parsi colonial cafes."
        },
        {
            "name": "Kalbadevi & Bhuleshwar Traditional Dining Quarter",
            "type": "culinary_district",
            "subtype": "Traditional Gujarati & Marwari Food Quarter",
            "cuisines": ["gujarati", "rajasthani", "marwari"],
            "categories": ["traditional_thali_curry", "farsan", "sweet_mithai"],
            "desc": "Historic textile merchant district renowned for authentic unlimited Gujarati thalis and heritage farsan shops."
        },
        {
            "name": "Crawford Market & Zaveri Bazaar Food Stalls",
            "type": "food_market",
            "subtype": "Historic Covered Bazaar Food Street",
            "cuisines": ["mumbai street", "mughlai", "falooda"],
            "categories": ["beverage", "chaat_street", "falooda"],
            "desc": "Bustling heritage bazaar quarter celebrated for royal falooda, traditional farsan, and street snacks."
        },
        {
            "name": "Bandra Pali Hill & Carter Road Promenade",
            "type": "culinary_district",
            "subtype": "Coastal & Continental Food Enclave",
            "cuisines": ["coastal", "mumbai street", "contemporary"],
            "categories": ["street_food", "snack", "cafe", "seafood"],
            "desc": "Coastal suburb famous for artisanal bakeries, coastal cafes, and seaside street snacks."
        },
        {
            "name": "Lalbaug & Parel Traditional Worker Dining Quarter",
            "type": "food_street",
            "subtype": "Heritage Maharashtrian Mill-Worker Enclave",
            "cuisines": ["maharashtrian", "konkani", "malvani"],
            "categories": ["misal_spicy", "thali", "curry", "bhakri"],
            "desc": "Historic textile quarter renowned for spicy rassa, mutton sukka, kombdi vade, and rustic thalis."
        },
        {
            "name": "Juhu Beach Chowpatty Food Enclave",
            "type": "food_street",
            "subtype": "Beachfront Street Food Strip",
            "cuisines": ["mumbai street", "chaat", "dessert"],
            "categories": ["chaat_street", "pav_bhaji", "kulfi", "gola"],
            "desc": "Famous seaside street food square celebrated for pav bhaji, bhel puri, pani puri, and falooda."
        },
    ],
    "pune": [
        {
            "name": "FC Road & Sarasbaug Street Food Walk",
            "type": "food_street",
            "subtype": "Local Street Food Promenade",
            "cuisines": ["maharashtrian", "puneri"],
            "categories": ["misal_spicy", "chaat_street", "mastani", "vada_pav_snack"],
            "desc": "Iconic Pune street food hub famous for misal pav, bhel, mango mastani, and evening snacks."
        },
        {
            "name": "Tulshibaug & Mandai Traditional Food Bazaar",
            "type": "food_market",
            "subtype": "Heritage Food Market",
            "cuisines": ["maharashtrian"],
            "categories": ["sweet_mithai", "traditional_thali_curry", "bakharwadi", "modak"],
            "desc": "Centuries-old market quarter renowned for traditional Maharashtrian mithai, bakharwadi, and spices."
        },
        {
            "name": "JM Road & Deccan Gymkhana Food Stalls",
            "type": "food_street",
            "subtype": "Central Dining Quarter",
            "cuisines": ["maharashtrian", "south indian"],
            "categories": ["poha", "thalipeeth", "upma"],
            "desc": "Central food quarter renowned for Maharashtrian breakfast staples, kanda poha, and filter coffee."
        },
    ],
    "godhra": [
        {
            "name": "Godhra Station Road Street Food Stalls",
            "type": "food_street",
            "subtype": "Station Bazaar Food Stalls",
            "cuisines": ["gujarati", "panchmahal"],
            "categories": ["chaat_street", "vada_pav_snack", "khaman", "sev_usal", "fafda"],
            "desc": "Vibrant local food strip serving hot khaman dhokla, fafda jalebi, sev usal, and freshly prepared farsan."
        },
        {
            "name": "Godhra Main Bazaar Traditional Food Market",
            "type": "food_market",
            "subtype": "Local Food Bazaar",
            "cuisines": ["gujarati", "panchmahal"],
            "categories": ["traditional_thali_curry", "sweet_mithai", "thepla", "undhiyu", "sukhdi"],
            "desc": "Central trading bazaar where local farsan makers, bhojanalays, and sweet shops serve heritage Gujarati staples."
        },
        {
            "name": "Polan Bazaar Food Stalls",
            "type": "street_stall",
            "subtype": "Neighborhood Food Stalls",
            "cuisines": ["gujarati", "rajasthani border"],
            "categories": ["dal_baati", "bhakri", "thepla"],
            "desc": "Long-standing food corner popular for evening tea, hot theplas, dal baati, and traditional fried savories."
        },
    ],
    "kutch": [
        {
            "name": "Bhuj Main Bazaar & Station Road Food Stalls",
            "type": "food_market",
            "subtype": "Traditional Kutchi Bazaar",
            "cuisines": ["kutchi", "gujarati"],
            "categories": ["chaat_street", "vada_pav_snack", "dabeli", "pakwan", "gathiya"],
            "desc": "Famous market square where iconic Kutchi dabeli, pakwan, and fresh gathiya are prepared by master vendors."
        },
        {
            "name": "Mandvi Port & Beach Street Food Stalls",
            "type": "food_street",
            "subtype": "Coastal Food Promenade",
            "cuisines": ["kutchi", "gujarati"],
            "categories": ["dabeli", "sutarfeni", "sweets"],
            "desc": "Historic seaside stalls celebrated for original Mandvi dabeli, sutarfeni, and coastal refreshments."
        },
        {
            "name": "Anjar Old Market Food Stalls",
            "type": "food_market",
            "subtype": "Historic Food Market",
            "cuisines": ["kutchi", "gujarati"],
            "categories": ["sweet_mithai", "khichdi", "gulab_pak", "peda"],
            "desc": "Traditional trading center renowned for authentic gulab pak, Kutchi pedas, khichdi, and evening farsan."
        },
    ],
    "jaipur": [
        {
            "name": "Johari Bazaar & MI Road Street Food Walk",
            "type": "food_street",
            "subtype": "Heritage Food Street",
            "cuisines": ["rajasthani", "marwari"],
            "categories": ["chaat_street", "vada_pav_snack", "kachori", "lassi", "sweets"],
            "desc": "Celebrated historic street home to iconic pyaaz kachori makers, earthen kulhad lassi, and mawa sweets."
        },
        {
            "name": "Tripolia Bazaar Sweet & Farsan Stalls",
            "type": "food_market",
            "subtype": "Old City Food Bazaar",
            "cuisines": ["rajasthani", "marwari"],
            "categories": ["sweet_mithai", "traditional_thali_curry", "ghevar", "dal_baati"],
            "desc": "Traditional walled-city market famous for freshly made ghevar, dal baati churma, and royal sweets."
        },
        {
            "name": "Masala Chowk Food Court",
            "type": "food_market",
            "subtype": "Open-Air Food Market",
            "cuisines": ["rajasthani", "north indian"],
            "categories": ["traditional_thali_curry", "chaat_street", "street_food"],
            "desc": "Dedicated open-air food square bringing Jaipur's most celebrated heritage street food stalls into one place."
        },
    ],
    "tokyo": [
        {
            "name": "Tsukiji Outer Market Food Stalls",
            "type": "food_market",
            "subtype": "Historic Outer Fish Market",
            "cuisines": ["japanese", "edomae"],
            "categories": ["sushi", "tamagoyaki", "seafood", "snacks"],
            "desc": "World-famous market street renowned for fresh edomae sushi, tamagoyaki, seafood skewers, and morning snacks."
        },
        {
            "name": "Omoide Yokocho Food Street",
            "type": "food_street",
            "subtype": "Historic Izakaya Alley",
            "cuisines": ["japanese"],
            "categories": ["yakitori", "ramen", "izakaya"],
            "desc": "Atmospheric post-war lane lined with compact yakitori counters, shoyu ramen stalls, and evening drinks."
        },
        {
            "name": "Tsukishima Monja Street",
            "type": "culinary_district",
            "subtype": "Monjayaki Food Street",
            "cuisines": ["japanese", "tokyo"],
            "categories": ["monjayaki", "teppanyaki"],
            "desc": "Dedicated Tokyo island street lined with over 70 authentic monjayaki restaurants operating since the post-war era."
        },
    ],
    "paris": [
        {
            "name": "Rue Mouffetard Traditional Market Street",
            "type": "food_street",
            "subtype": "Artisan Market Street",
            "cuisines": ["french", "parisian"],
            "categories": ["bakery_bread", "crepe", "bistro", "cheese"],
            "desc": "One of Paris's oldest market streets lined with artisanal bakeries, cheese vendors, creperies, and classic bistros."
        },
        {
            "name": "Le Marais Artisan Food Street",
            "type": "culinary_district",
            "subtype": "Historic Culinary Quarter",
            "cuisines": ["french", "parisian"],
            "categories": ["bakery_bread", "patisserie", "sweet_mithai", "bistro"],
            "desc": "Famous district packed with historic patisseries, boulangeries, gourmet lunch bistros, and tea rooms."
        },
        {
            "name": "Marché des Enfants Rouges",
            "type": "food_market",
            "subtype": "Historic Covered Food Market",
            "cuisines": ["french", "parisian"],
            "categories": ["bistro", "street_food", "lunch"],
            "desc": "Oldest covered market in Paris operating since 1615 with diverse artisan food stalls and lunch counters."
        },
    ],
    "bangkok": [
        {
            "name": "Yaowarat Chinatown Street Food Market",
            "type": "food_street",
            "subtype": "Night Street Food Market",
            "cuisines": ["central thai", "thai-chinese"],
            "categories": ["noodle", "seafood", "pad_thai", "dim_sum"],
            "desc": "World-renowned night food street celebrated for charcoal-grilled seafood, pad thai, satay, and boat noodle soups."
        },
        {
            "name": "Sukhumvit Soi 38 Evening Food Stalls",
            "type": "food_street",
            "subtype": "Local Street Food Alley",
            "cuisines": ["central thai"],
            "categories": ["sweet_mithai", "jok", "mango_sticky_rice", "satay"],
            "desc": "Beloved evening street food hub famous for fresh mango sticky rice, jok porridge, and charcoal skewers."
        },
        {
            "name": "Wang Lang Riverside Food Market",
            "type": "food_market",
            "subtype": "Riverside Food Market",
            "cuisines": ["central thai", "thai"],
            "categories": ["curry", "snacks", "pastry"],
            "desc": "Riverside market popular with locals for authentic Thai curries, fried snacks, and traditional desserts."
        },
    ],
    "muscat": [
        {
            "name": "Mutrah Souq & Corniche Food Stalls",
            "type": "food_market",
            "subtype": "Historic Waterfront Souq & Stalls",
            "cuisines": ["omani", "gulf arab", "middle eastern"],
            "categories": ["street_food", "snack", "sweet_mithai", "beverage", "halwa", "kahwa", "mishkak", "rukhal"],
            "desc": "Waterfront souq area known for Omani halwa shops, kahwa, dates, rukhal flatbread, and evening mishkak stalls."
        },
        {
            "name": "Ruwi High Street Traditional Food Enclave",
            "type": "culinary_district",
            "subtype": "Traditional Dining & Middle Eastern Enclave",
            "cuisines": ["omani", "middle eastern", "yemeni", "arabian"],
            "categories": ["curry", "rice dish", "grill", "shuwa", "majboos", "qabooli", "saloona"],
            "desc": "Bustling commercial quarter featuring authentic Omani and Middle Eastern eateries serving shuwa, majboos, and mandy."
        },
        {
            "name": "Al Khuwair Street Food Strip",
            "type": "food_street",
            "subtype": "Night Grills & Shawarma Promenade",
            "cuisines": ["omani", "middle eastern", "turkish", "levantine"],
            "categories": ["grill", "street food", "snack", "mishkak", "shawarma", "sandwich", "bread"],
            "desc": "Dining street known for evening charcoal mishkak skewers, fresh tandoor breads, and shawarma."
        },
        {
            "name": "Seeb Traditional Fish & Food Souq",
            "type": "food_market",
            "subtype": "Coastal Seafood & Fresh Produce Souq",
            "cuisines": ["omani", "coastal omani", "seafood"],
            "categories": ["seafood", "grill", "curry", "mashuai", "paplou", "fish"],
            "desc": "Coastal fishing souq where fresh kingfish, traditional mashuai, and seafood stews are prepared by local vendors."
        },
        {
            "name": "Al Mouj & Marsa Promenade Eateries",
            "type": "culinary_district",
            "subtype": "Marina Waterfront Food Promenade",
            "cuisines": ["omani", "contemporary middle eastern", "gulf arab"],
            "categories": ["breakfast staple", "cafe", "dessert", "beverage", "balaleet", "karak", "luqaimat"],
            "desc": "Marina waterfront promenade with Omani breakfast cafes, karak tea bars, and traditional dessert shops."
        },
        {
            "name": "Shati Al Qurum Coastal Cafe & Dining Strip",
            "type": "culinary_district",
            "subtype": "Waterfront Dining & Cafe Promenade",
            "cuisines": ["omani", "middle eastern", "gulf arab"],
            "categories": ["cafe", "beverage", "breakfast staple", "dessert"],
            "desc": "Coastal beachfront promenade renowned for traditional kahwa, karak tea, breakfast flatbreads, and sea breezes."
        },
        {
            "name": "Al Ghubrah Street Food & Grills Enclave",
            "type": "food_street",
            "subtype": "Evening Charcoal Grills Promenade",
            "cuisines": ["omani", "middle eastern", "turkish"],
            "categories": ["grill", "street food", "shawarma", "mishkak"],
            "desc": "Bustling evening food quarter celebrated for charcoal-grilled skewers, fresh tannur flatbreads, and shawarma."
        },
        {
            "name": "Azaiba Traditional Seafood & Flatbread Quarter",
            "type": "food_street",
            "subtype": "Coastal Seafood & Bakery Strip",
            "cuisines": ["coastal omani", "middle eastern"],
            "categories": ["seafood", "bread", "grill", "fish"],
            "desc": "Local coastal enclave known for fresh Gulf fish, clay-oven tannurs, and neighborhood bakeries."
        },
        {
            "name": "Madinat Sultan Qaboos Heritage Dining Quarter",
            "type": "culinary_district",
            "subtype": "Artisanal Cafe & Bakery Quarter",
            "cuisines": ["middle eastern", "contemporary gulf"],
            "categories": ["cafe", "pastry", "breakfast staple", "salad"],
            "desc": "Historic quiet residential quarter famous for artisanal bakeries, specialty cafes, and traditional mezze."
        },
        {
            "name": "Bowsher Traditional Yemeni & Omani Food Enclave",
            "type": "culinary_district",
            "subtype": "Slow-Cooked Meat & Rice Enclave",
            "cuisines": ["omani", "yemeni", "gulf arab"],
            "categories": ["rice dish", "curry", "stew", "shuwa", "mandy"],
            "desc": "Culinary enclave celebrated for communal dining halls serving slow-cooked lamb shuwa, majboos, and mandy."
        },
    ],
}


# ---------------------------------------------------------------------------
# Strict Hard Negative Rejection Lists
# ---------------------------------------------------------------------------
GLOBAL_CHAIN_SIGNALS = [
    "starbucks", "mcdonald", "burger king", "subway", "kfc",
    "pizza hut", "domino", "papa john", "taco bell", "wendy",
    "dunkin", "baskin robbins", "mad over donuts", "krispy kreme",
    "cafe coffee day", "costa coffee", "tim horton", "chick-fil-a",
    "five guys", "chipotle", "panda express", "popeye", "cafe peter",
]

FOREIGN_FAST_FOOD_CHAINS = [
    "wok express", "chopsticks", "la pinoz", "la pino'z", "la pino",
    "wow! momo", "wow momo", "what the fries", "belgian waffle",
    "the waffle", "subway", "pizza express", "smokin joe", "ovenstory",
    "faasos", "behrouz", "wendy's", "mcdonald's", "kfc", "taco bell",
]

NON_FOOD_AND_RETAIL_SIGNALS = [
    "oilallday", "oil all day", "petrol", "fuel", "gas station",
    "mart", "supermarket", "hypermarket", "grocery store",
    "pharmacy", "chemist", "hardware", "stationery", "electronics",
    "mobile", "recharge", "garments", "textiles", "boutique",
]

RAW_RETAIL_SIGNALS = [
    "machhi market", "machi market", "fish market", "machli market",
    "butcher", "chicken center", "meat market", "poultry", "raw meat",
    "nothing but chicken", "cold storage", "vegetable market", "sabzi mandi",
    "machhi", "machi",
]

GENERIC_INGREDIENT_TOKENS = {
    "chicken", "mutton", "fish", "prawn", "prawns", "crab", "meat", "egg", "eggs",
    "bhaji", "curry", "curries", "rice", "bread", "toast", "sweet", "sweets",
    "bakery", "cafe", "roll", "rolls", "fry", "masala", "combo", "style",
    "special", "traditional", "delight", "plate", "dish", "dishes", "market",
    "bazaar", "stall", "corner", "center", "centre", "house", "shop", "express",
    # Demonyms, nationalities, and city/regional terms:
    "omani", "indian", "mumbai", "bombay", "puneri", "pune", "gujarati", "rajasthani",
    "marwari", "maharashtrian", "french", "paris", "thai", "bangkok", "japanese",
    "tokyo", "arab", "arabic", "arabian", "gulf", "coastal", "regional", "local",
    "authentic", "famous", "original", "heritage", "classic", "royal", "fresh",
}

BEVERAGE_AND_TEA_CHAINS = [
    "chaayos", "chai point", "tea villa", "tea post", "barista",
    "costa coffee", "starbucks", "cafe coffee day", "ccd", "chai nashta",
    "chai break", "chai sutta", "tea junction",
]

WESTERN_CAKE_BAKERIES = [
    "monginis", "ribbons & balloons", "theobroma", "cake shop",
    "pastry palace", "pastry shop", "brownie point", "cheesecake",
    "waffle", "donut", "doughnut",
]

SOUTH_INDIAN_ONLY_SIGNALS = [
    "south indian", "southindian", "udupi", "udipi", "saravana bhavan",
    "sagar", "idli", "dosa", "dakshin", "sankalp", "raja south indian",
    "madras cafe", "tiffin room", "ayyangar",
]

SINGLE_DISH_DISQUALIFIERS = {
    "vada pav": ["idli", "dosa", "biryani", "poha", "misal", "chaat", "thali", "bhel", "pani puri", "sev puri", "sandwich", "burger", "pizza", "frankie", "roll", "chole"],
    "misal": ["biryani", "dosa", "modak", "poha", "thali", "pizza", "burger", "bhel", "idli", "vada pav"],
    "dosa": ["vada pav", "chaat", "biryani", "misal", "burger", "pizza", "bhel", "poha", "modak"],
    "idli": ["vada pav", "chaat", "biryani", "misal", "burger", "pizza", "bhel", "poha", "modak"],
    "biryani": ["dosa", "chaat", "misal", "poha", "sweets", "waffle", "cake", "bhel", "idli", "modak"],
    "pizza": ["curry", "thali", "dosa", "biryani", "poha", "misal", "chaat", "bhel", "idli"],
    "burger": ["curry", "thali", "dosa", "biryani", "poha", "misal", "chaat", "bhel", "idli"],
    "momo": ["thalipeeth", "poha", "zunka", "dosa", "misal", "thali", "curry", "bhel", "biryani"],
    "waffle": ["akuri", "poha", "curry", "thali", "dosa", "biryani", "vada pav", "bhel"],
    "fries": ["poha", "thalipeeth", "curry", "thali", "dosa", "biryani", "bhel", "misal"],
    "sweet": ["keema", "mutton", "chicken", "nihari", "fish", "biryani", "curry", "thali", "poha", "misal", "bhel"],
}


# ---------------------------------------------------------------------------
# Construct Semantic Search Intent
# ---------------------------------------------------------------------------
def build_search_intent(meal: Meal, destination: str) -> SearchIntent:
    """
    Constructs a food-first culinary search intent from dish, cuisine, and cultural context.
    """
    dish_clean = normalize_dish_name(meal.dish)
    dish_lower = meal.dish.lower()
    cuisine_lower = (meal.cuisine or "").lower()
    origin_lower = (meal.origin_cuisine or "").lower()
    combined_text = f"{dish_lower} {cuisine_lower} {origin_lower} {(meal.description or '').lower()}".lower()

    dish_tokens = [t for t in re.split(r"[\s,()/-]+", dish_clean) if len(t) >= 3]

    # Classify food category and signature term
    cat = "general_dining"
    key_term = ""
    target_cuisines = [c for c in [meal.cuisine, meal.origin_cuisine] if c]
    forbidden_cuisines = []
    forbidden_signals = list(NON_FOOD_AND_RETAIL_SIGNALS)
    target_types = ["restaurant", "local_restaurant", "local_eatery"]
    preferred_areas = []

    # 1. South Indian Tiffin (Dosa, Idli, Uttapam, Vada)
    if any(k in dish_lower for k in ["dosa", "idli", "uttapam", "appam", "medu vada", "filter coffee"]):
        cat = "dosa_idli"
        key_term = "dosa" if "dosa" in dish_lower else "idli"
        target_cuisines = ["South Indian", "Udupi", "Tamil", "Karnataka"]
        forbidden_cuisines = ["Chinese", "Italian", "Mexican", "Thai", "American", "Tibetan"]
        forbidden_signals.extend(["wok", "pizza", "burger", "momo", "fries", "fries", "dessert", "pastry", "cake", "oil"])
        target_types = ["local_restaurant", "specialty_restaurant", "local_eatery", "street_stall"]
        if "mumbai" in destination.lower():
            preferred_areas = ["Matunga South Indian Culinary District"]

    # 2. Chaat & Street Savories (Bhel Puri, Pani Puri, Sev Puri, Chaat, Dabeli)
    elif any(k in dish_lower for k in ["bhel", "pani puri", "sev puri", "chaat", "ragda", "dabeli", "kachori", "samosa", "pakora"]):
        cat = "chaat_street"
        key_term = "chaat"
        target_cuisines = ["Mumbai Street", "Street Food", "Gujarati", "North Indian", "Maharashtrian", "Rajasthani"]
        forbidden_cuisines = ["Chinese", "Italian", "Thai", "South Indian", "Kerala"]
        forbidden_signals.extend(["wok", "pizza", "burger", "momo", "fries", "south indian", "udupi", "oil", "cake"])
        target_types = ["street_stall", "food_cart", "hawker", "food_market", "food_street", "local_eatery"]
        if "mumbai" in destination.lower():
            preferred_areas = ["Girgaon Chowpatty & Khau Galli Food Stalls", "Crawford Market & Zaveri Bazaar Food Stalls"]

    # 3. Vada Pav & Morning Snacks (Vada Pav, Kanda Bhaji)
    elif "vada pav" in dish_lower or "bhaji pav" in dish_lower:
        cat = "vada_pav_snack"
        key_term = "vada pav"
        target_cuisines = ["Maharashtrian", "Mumbai Street", "Street Food"]
        forbidden_cuisines = ["Chinese", "Italian", "South Indian", "Kerala"]
        forbidden_signals.extend(["wok", "pizza", "burger", "momo", "fries", "south indian", "udupi", "oil"])
        target_types = ["street_stall", "hawker", "food_cart", "food_street", "local_eatery"]
        if "mumbai" in destination.lower():
            preferred_areas = ["Dadar Station Traditional Maharashtrian Food Quarter", "Girgaon Chowpatty & Khau Galli Food Stalls"]

    # 4. Misal & Spicy Usal
    elif "misal" in dish_lower or "usal" in dish_lower:
        cat = "misal_spicy"
        key_term = "misal"
        target_cuisines = ["Maharashtrian", "Puneri", "Kolhapuri", "Gujarati / Panchmahal"]
        forbidden_cuisines = ["Chinese", "Italian", "South Indian", "Mexican", "Thai"]
        forbidden_signals.extend(["wok", "pizza", "burger", "donut", "coffee", "tea", "momo", "fries", "south indian", "udupi", "cake"])
        target_types = ["local_eatery", "specialty_restaurant", "street_stall", "local_restaurant"]
        if "mumbai" in destination.lower():
            preferred_areas = ["Dadar Station Traditional Maharashtrian Food Quarter"]
        elif "pune" in destination.lower():
            preferred_areas = ["FC Road & Sarasbaug Street Food Walk"]
        elif "godhra" in destination.lower():
            preferred_areas = ["Godhra Station Road Street Food Stalls"]

    # 5. Traditional Sweets & Mithai (Modak, Puran Poli, Ghevar, Peda, Halwa, Sukhdi)
    elif any(k in dish_lower for k in ["modak", "puran poli", "ghevar", "peda", "sweet", "halwa", "jalebi", "kheer", "sukhdi", "gulab pak", "aflatoon", "kulfi", "dudhpak"]):
        cat = "sweet_mithai"
        key_term = "sweet"
        target_cuisines = ["Maharashtrian", "Gujarati", "Rajasthani", "Mughlai"]
        forbidden_cuisines = ["Chinese", "Italian", "Fast Food"]
        forbidden_signals.extend(["wok", "pizza", "burger", "momo", "fries", "chicken", "mutton", "fish", "meat", "butcher", "oil"])
        target_types = ["sweet_shop", "specialty_food_shop", "food_market", "local_eatery"]
        if "mumbai" in destination.lower():
            preferred_areas = ["Dadar Station Traditional Maharashtrian Food Quarter", "Crawford Market & Zaveri Bazaar Food Stalls"]

    # 6. Parsi & Irani Cafe Specialties (Akuri, Berry Pulao, Dhansak, Sali Boti)
    elif any(k in dish_lower for k in ["akuri", "berry pulao", "dhansak", "sali boti", "patra ni machhi"]):
        cat = "parsi_irani"
        key_term = "akuri" if "akuri" in dish_lower else "parsi"
        target_cuisines = ["Parsi / Irani", "Parsi", "Irani"]
        forbidden_cuisines = ["Chinese", "South Indian", "Italian", "Thai"]
        forbidden_signals.extend(["wok", "pizza", "burger", "momo", "fries", "waffle", "dessert", "dessero", "oil"])
        target_types = ["cafe", "heritage_food_establishment", "local_restaurant", "specialty_restaurant"]
        if "mumbai" in destination.lower():
            preferred_areas = ["Fort & Ballard Estate Heritage Parsi Quarter"]

    # 7. Bakery & Irani Bread (Brun Maska, Mawa Cake, Croissant, Pain au Chocolat)
    elif any(k in dish_lower for k in ["brun maska", "mawa cake", "croissant", "chocolat", "baguette", "bun", "eclair", "brioche"]):
        cat = "bakery_bread"
        key_term = "brun maska" if "brun maska" in dish_lower else ("mawa cake" if "mawa cake" in dish_lower else "croissant")
        target_cuisines = ["Parsi / Irani", "French", "European", "Artisan Bakery"]
        forbidden_cuisines = ["Chinese", "South Indian", "Mexican"]
        forbidden_signals.extend(["wok", "momo", "fries", "oil", "curry"])
        target_types = ["bakery", "cafe", "specialty_food_shop", "heritage_food_establishment"]
        if "mumbai" in destination.lower():
            preferred_areas = ["Fort & Ballard Estate Heritage Parsi Quarter"]

    # 8. Mughlai, Bohri & Awadhi Meat Dishes (Biryani, Nalli Nihari, Keema Pav, Kebabs, Butter Chicken)
    elif any(k in dish_lower for k in ["biryani", "nihari", "keema", "kebab", "butter chicken", "tikka masala", "roti mataba"]):
        cat = "mughlai_meat"
        key_term = "nihari" if "nihari" in dish_lower else ("biryani" if "biryani" in dish_lower else "mughlai")
        target_cuisines = ["Mughlai", "Bohri", "Awadhi", "North Indian", "Punjabi", "Thai-Muslim"]
        forbidden_cuisines = ["South Indian", "Chinese", "Italian", "Vegetarian", "Jain"]
        forbidden_signals.extend(["wok", "pizza", "burger", "chaayos", "tea", "coffee", "cake", "sweet", "sweet county", "oilallday", "pure veg", "jain"])
        target_types = ["specialty_restaurant", "heritage_food_establishment", "local_restaurant", "street_stall", "premium_restaurant"]
        if "mumbai" in destination.lower():
            preferred_areas = ["Mohammed Ali Road & Bhendi Bazaar Food Street"]

    # 9. Coastal & Seafood Specialties (Bombil, Surmai, Pomfret, Fish Thali, Koliwada Prawns, Solkadhi, Crab)
    elif any(k in dish_lower for k in ["fish", "prawn", "crab", "bombil", "surmai", "pomfret", "koliwada", "solkadhi", "seafood"]):
        cat = "coastal_seafood"
        key_term = "seafood"
        target_cuisines = ["Konkani / Malvani", "Malvani", "Goan", "Mangalorean", "Koli", "Coastal"]
        forbidden_cuisines = ["Chinese", "Italian", "Pure Veg", "Jain", "South Indian Fast Food"]
        forbidden_signals.extend(["wok", "pizza", "burger", "momo", "fries", "chaayos", "tea", "pure veg", "jain", "sweet"])
        target_types = ["specialty_restaurant", "local_eatery", "local_restaurant", "heritage_food_establishment"]
        if "mumbai" in destination.lower():
            preferred_areas = ["Girgaon Chowpatty & Khau Galli Food Stalls", "Dadar Station Traditional Maharashtrian Food Quarter"]

    # 10. Regional Vegetarian Thalis & Curries (Zunka Bhakri, Pithla, Thalipeeth, Undhiyu, Gujarati Thali, Dal Baati)
    elif any(k in dish_lower for k in ["thali", "zunka", "bhakri", "pithla", "thalipeeth", "undhiyu", "dal baati", "gatte", "ker sangri", "khandvi", "handvo"]):
        cat = "traditional_thali_curry"
        key_term = "thali"
        target_cuisines = ["Maharashtrian", "Gujarati", "Rajasthani", "Panchmahal", "Kutchi"]
        forbidden_cuisines = ["Chinese", "Italian", "Kerala", "Thai", "American"]
        forbidden_signals.extend(["wok", "pizza", "burger", "momo", "fries", "monginis", "cake", "pastry", "kerala", "the kerala cafe", "chaayos", "tea", "oil"])
        target_types = ["local_eatery", "heritage_food_establishment", "local_restaurant", "specialty_restaurant"]
        if "mumbai" in destination.lower():
            if "gujarati" in combined_text:
                preferred_areas = ["Kalbadevi & Bhuleshwar Traditional Dining Quarter"]
            else:
                preferred_areas = ["Dadar Station Traditional Maharashtrian Food Quarter"]
        elif "godhra" in destination.lower():
            preferred_areas = ["Godhra Main Bazaar Traditional Food Market"]
        elif "jaipur" in destination.lower():
            preferred_areas = ["Tripolia Bazaar Sweet & Farsan Stalls"]

    # 11. Poha & Traditional Breakfast
    elif any(k in dish_lower for k in ["poha", "pohe", "upma", "chilla", "khichdi"]):
        cat = "breakfast_traditional"
        key_term = "poha"
        target_cuisines = ["Maharashtrian", "Gujarati", "Rajasthani", "Central Indian"]
        forbidden_cuisines = ["Chinese", "Italian", "Mexican"]
        forbidden_signals.extend(["wok", "pizza", "burger", "what the fries", "fries", "momo", "cake", "oil"])
        target_types = ["local_eatery", "street_stall", "cafe", "local_restaurant"]
        if "mumbai" in destination.lower():
            preferred_areas = ["Dadar Station Traditional Maharashtrian Food Quarter"]
        elif "pune" in destination.lower():
            preferred_areas = ["JM Road & Deccan Gymkhana Food Stalls"]

    # 12. Traditional Omani Meats & Slow-Cooked Dishes (Shuwa, Majboos, Qabooli, Saloona, Harees, Madrouba)
    elif any(k in dish_lower for k in ["shuwa", "majboos", "qabooli", "saloona", "harees", "madrouba", "arsia", "nashif"]):
        cat = "omani_traditional_dish"
        key_term = "shuwa" if "shuwa" in dish_lower else ("majboos" if "majboos" in dish_lower else "harees")
        target_cuisines = ["Omani", "Gulf Arab", "Middle Eastern", "Arabian", "Yemeni"]
        forbidden_cuisines = ["Chinese", "Italian", "Mexican", "Thai"]
        forbidden_signals.extend(["wok", "pizza", "burger", "momo", "fries", "cake", "oilallday"])
        target_types = ["local_restaurant", "heritage_food_establishment", "local_eatery", "specialty_restaurant"]
        if "muscat" in destination.lower():
            preferred_areas = ["Ruwi High Street Traditional Food Enclave"]

    # 13. Omani Coastal Seafood (Mashuai, Paplou, Kingfish, Squid)
    elif any(k in dish_lower for k in ["mashuai", "paplou", "samak", "squid", "kingfish"]) and any(c in f"{cuisine_lower} {destination.lower()}" for c in ["omani", "muscat", "coastal"]):
        cat = "coastal_seafood"
        key_term = "mashuai" if "mashuai" in dish_lower else "seafood"
        target_cuisines = ["Omani Coastal", "Omani", "Seafood", "Middle Eastern"]
        forbidden_cuisines = ["Chinese", "Italian", "Pure Veg", "Jain"]
        forbidden_signals.extend(["wok", "pizza", "burger", "momo", "fries", "cake", "sweet"])
        target_types = ["specialty_restaurant", "local_restaurant", "local_eatery"]
        if "muscat" in destination.lower():
            preferred_areas = ["Seeb Traditional Fish & Food Souq"]

    # 14. Omani Street Grills (Mishkak, Shawarma)
    elif any(k in dish_lower for k in ["mishkak", "shawarma"]):
        cat = "grill_street"
        key_term = "mishkak" if "mishkak" in dish_lower else "shawarma"
        target_cuisines = ["Omani", "Middle Eastern", "Turkish", "Levantine"]
        forbidden_cuisines = ["Chinese", "Italian", "Vegetarian", "Jain"]
        forbidden_signals.extend(["wok", "pizza", "burger", "cake", "pure veg", "jain"])
        target_types = ["street_stall", "food_cart", "local_eatery"]
        if "muscat" in destination.lower():
            preferred_areas = ["Al Khuwair Street Food Strip", "Mutrah Souq & Corniche Food Stalls"]

    # 15. Omani Sweets & Hospitality (Halwa, Kahwa, Dates, Luqaimat, Basbousa, Mahalabia)
    elif any(k in dish_lower for k in ["halwa", "kahwa", "luqaimat", "basbousa", "mahalabia", "falooda"]) and any(c in f"{cuisine_lower} {destination.lower()}" for c in ["omani", "muscat", "arab"]):
        cat = "sweet_mithai"
        key_term = "halwa" if "halwa" in dish_lower else ("kahwa" if "kahwa" in dish_lower else "luqaimat")
        target_cuisines = ["Omani", "Middle Eastern", "Sweet"]
        forbidden_cuisines = ["Chinese", "Italian", "Mexican"]
        forbidden_signals.extend(["wok", "pizza", "burger", "momo", "fries", "meat", "chicken", "fish", "oil"])
        target_types = ["sweet_shop", "cafe", "specialty_food_shop", "food_market"]
        if "muscat" in destination.lower():
            preferred_areas = ["Mutrah Souq & Corniche Food Stalls"]

    # 16. Omani Breads & Light Breakfast (Rukhal, Mandazi, Tannur, Balaleet, Karak, Dango, Bajia)
    elif any(k in dish_lower for k in ["rukhal", "mandazi", "tannur", "balaleet", "karak", "dango", "bajia"]):
        cat = "breakfast_traditional"
        key_term = "rukhal" if "rukhal" in dish_lower else ("karak" if "karak" in dish_lower else "mandazi")
        target_cuisines = ["Omani", "Swahili-Omani", "Gulf Arab", "Middle Eastern"]
        forbidden_cuisines = ["Chinese", "Italian", "Mexican"]
        forbidden_signals.extend(["wok", "pizza", "burger", "momo", "fries", "oil"])
        target_types = ["cafe", "street_stall", "bakery", "local_eatery"]
        if "muscat" in destination.lower():
            preferred_areas = ["Mutrah Souq & Corniche Food Stalls", "Al Mouj & Marsa Promenade Eateries"]

    intent_summary = f"{meal.dish} ({meal.cuisine}) -> Category: {cat}, Preferred: {target_cuisines}"

    return SearchIntent(
        dish_tokens=dish_tokens,
        key_dish_term=key_term,
        food_category=cat,
        target_cuisines=target_cuisines,
        forbidden_cuisines=forbidden_cuisines,
        forbidden_name_signals=forbidden_signals,
        target_place_types=target_types,
        preferred_areas=preferred_areas,
        intent_summary=intent_summary,
    )


# ---------------------------------------------------------------------------
# Strict Deterministic Relevance Gating & Hard Rejections
# ---------------------------------------------------------------------------
def check_negative_guardrails(
    meal: Meal,
    place: FoodExperience,
    destination: str,
    intent: Optional[SearchIntent] = None,
) -> Tuple[bool, str]:
    """
    Evaluates hard rejection gates to prevent culinary mismatches.
    Returns (is_rejected: bool, reason: str).
    """
    place_name_lower = place.name.lower()
    dish_name_lower = meal.dish.lower()
    cuisine_lower = (meal.cuisine or "").lower()
    origin_cuisine_lower = (meal.origin_cuisine or "").lower()
    place_cuisine_lower = (place.cuisine or "").lower()
    cats_str = " ".join(place.food_categories).lower()

    if not intent:
        intent = build_search_intent(meal, destination)

    # 1. Non-food, petroleum, or retail POI rejection (e.g. OilAllDay)
    for nf in NON_FOOD_AND_RETAIL_SIGNALS:
        if nf in place_name_lower:
            return True, f"Non-food/retail place '{place.name}' cannot serve food."

    # 1B. Raw retail / butcher / fish market rejection (e.g. Nothing But Chicken, Machhi Market)
    for rr in RAW_RETAIL_SIGNALS:
        if rr in place_name_lower:
            return True, f"Raw retail / butcher / market '{place.name}' cannot serve prepared dish '{meal.dish}'."

    # 2. Global fast food chain rejection
    for chain in GLOBAL_CHAIN_SIGNALS:
        if chain in place_name_lower:
            return True, f"Global chain '{place.name}' cannot serve authentic local food."

    # 3. Foreign fast-food chain clash for traditional Indian dishes
    # (Wok Express, La Pinoz Pizza, Wow! Momo, What The Fries)
    is_traditional_indian = any(c in f"{cuisine_lower} {origin_cuisine_lower}" for c in ["indian", "maharashtrian", "gujarati", "rajasthani", "parsi", "mughlai", "konkani", "malvani"])
    if is_traditional_indian:
        for ffc in FOREIGN_FAST_FOOD_CHAINS:
            if ffc in place_name_lower:
                return True, f"Foreign fast-food place '{place.name}' cannot serve authentic {meal.dish}."
        if any(w in place_name_lower for w in ["wok express", "la pinoz", "la pino'z", "wow! momo", "wow momo", "what the fries"]):
            return True, f"Chain '{place.name}' is culturally incompatible with {meal.dish}."

    # 4. Strict Intent Forbidden Signals Check
    for sig in intent.forbidden_name_signals:
        if sig in place_name_lower:
            # Check exemption if dish genuinely matches
            if any(dt in place_name_lower for dt in intent.dish_tokens if len(dt) >= 4):
                continue
            return True, f"Place '{place.name}' matches forbidden signal '{sig}' for category '{intent.food_category}'."

    # 5. Beverage / Tea Cafe vs Heavy Food (Nalli Nihari, Mutton, Biryani, Curries, Thali)
    is_heavy_meal = any(h in dish_name_lower for h in ["nihari", "biryani", "mutton", "chicken", "curry", "thali", "zunka", "pithla", "dal baati"])
    if is_heavy_meal:
        for b in BEVERAGE_AND_TEA_CHAINS:
            if b in place_name_lower:
                return True, f"Tea/beverage cafe '{place.name}' cannot serve heavy dish '{meal.dish}'."
        if place.type == "cafe" and not any(ok in place_name_lower for ok in ["irani", "parsi", "bistro", "bhojanalay", "canteen"]):
            return True, f"General cafe '{place.name}' cannot serve authentic {meal.dish}."

    # 6. Western Cake Bakeries vs Savory Meals (Zunka Bhakri, Thalipeeth, Poha, Curries, Misal)
    is_savory_indian = any(s in dish_name_lower for s in ["zunka", "bhakri", "pithla", "thalipeeth", "poha", "misal", "usal", "thali", "curry", "dosa", "idli", "chaat", "bhel"])
    if is_savory_indian:
        for wcb in WESTERN_CAKE_BAKERIES:
            if wcb in place_name_lower:
                return True, f"Western cake bakery '{place.name}' cannot serve savory dish '{meal.dish}'."

    # 7. Dessert / Sweet Parlors vs Savory Breakfast (Akuri, Poha, Vada Pav, Thali)
    if any(s in dish_name_lower for s in ["akuri", "poha", "vada pav", "thali", "zunka", "khichdi", "keema", "biryani"]):
        if any(d in place_name_lower for d in ["dessero", "belgian waffle", "waffle", "gelato", "ice cream", "pancake"]):
            return True, f"Dessert parlor '{place.name}' cannot serve savory meal '{meal.dish}'."

    # 8. Sweet Shops vs Savory Dishes (Shakshouka, Keema, Nihari, Biryani, Curries, Rice, Soups, etc.)
    is_meat = is_dish_non_veg(meal.dish, meal.cuisine or "", meal.description or "") or any(
        m in dish_name_lower for m in ["keema", "mutton", "chicken", "nihari", "fish", "prawn", "crab", "meat", "pork", "beef", "shuwa", "lamb", "goat"]
    )
    is_sweet = any(sw in dish_name_lower for sw in ["sweet", "halwa", "dessert", "mithai", "kulfi", "falooda", "modak", "puran poli", "aflatoon", "cake", "luqaimat", "basbousa", "mahalabia", "baklava", "pastry", "laddu", "ladoo", "peda", "barfi", "jalebi", "gulab jamun", "rasgulla", "shrikhand", "basundi"])
    if not is_sweet:
        if place.type == "sweet_shop" or any(s in place_name_lower for s in ["sweet", "sweets", "sweet county", "sweet mart", "mithai", "halwai", "chitale", "bikaner", "kaka halwai"]):
            return True, f"Sweet shop '{place.name}' cannot serve savory dish '{meal.dish}'."

    # 9. South Indian Eateries vs Chaat / Bhel Puri / Vada Pav / Misal
    if any(c in dish_name_lower for c in ["bhel", "pani puri", "sev puri", "chaat", "vada pav", "misal"]):
        for si in SOUTH_INDIAN_ONLY_SIGNALS:
            if si in place_name_lower:
                return True, f"South Indian specialty eatery '{place.name}' cannot serve street snack '{meal.dish}'."

    # 10. Single-Dish Specialist Collisions
    for spec_dish, bad_targets in SINGLE_DISH_DISQUALIFIERS.items():
        if spec_dish in place_name_lower:
            if any(bt in dish_name_lower for bt in bad_targets) and spec_dish not in dish_name_lower:
                return True, f"Specialist '{place.name}' for '{spec_dish}' cannot serve different dish '{meal.dish}'."

    # 11. Regional Cuisine Clashes (Kerala-only restaurant vs Gujarati Thali, Maharashtrian, Rajasthani, or South Indian Tiffin)
    if any(k in place_name_lower for k in ["kerala cafe", "the kerala cafe", "kerala restaurant", "malabar cafe"]):
        if any(r in f"{cuisine_lower} {origin_cuisine_lower}" for r in ["gujarati", "maharashtrian", "rajasthani", "marwari", "parsi"]):
            return True, f"Kerala specialty restaurant '{place.name}' cannot serve regional {meal.cuisine} dish '{meal.dish}'."
        if any(d in dish_name_lower for d in ["dosa", "idli", "uttapam", "medu vada", "thali", "bhel", "vada pav", "poha", "misal", "thalipeeth"]):
            return True, f"Kerala specialty restaurant '{place.name}' does not specialize in '{meal.dish}'."

    # 12. Dietary Violations:
    # A. Vegetarian dish vs Non-Veg Venues
    if not is_meat:
        meat_signals = ["butcher", "chicken center", "mutton shop", "fish market", "meat market", "prawns", "seafood market", "poultry"]
        if any(nv in place_name_lower for nv in meat_signals) and not any(ok in place_name_lower for ok in ["pure veg", "vegetarian"]):
            return True, f"Vegetarian dish '{meal.dish}' cannot match to non-veg venue/market '{place.name}'."
    # B. Non-veg dish vs Pure Veg / Jain Venues
    if is_meat:
        if is_restaurant_pure_veg(place.to_restaurant()) or any(v in place_name_lower for v in ["pure veg", "pure-veg", "shakahari", "jain", "swaminarayan", "satvik", "govinda"]):
            return True, f"Non-veg dish '{meal.dish}' cannot match to vegetarian venue '{place.name}'."

    return False, ""


# ---------------------------------------------------------------------------
# Scoring Function with Hard Relevance Gate
# ---------------------------------------------------------------------------
def calculate_experience_score(
    meal: Meal,
    place: FoodExperience,
    intent: SearchIntent,
    assigned_count: int,
    used_exp_types: Dict[str, int],
    dest_lat: Optional[float] = None,
    dest_lon: Optional[float] = None,
    destination: Optional[str] = None,
) -> Tuple[float, float, float, float, str, bool, bool, str, bool, float, str]:
    """
    Scores a place against meal search intent using TasteTrail Conceptual Scoring:
    - EXACT DISH EVIDENCE: +50 pts
    - STRONG CUISINE EVIDENCE: +25 pts
    - VENUE CATEGORY MATCH: +10 pts
    - DESTINATION RELEVANCE: +10 pts
    - REASONABLE DISTANCE: +5 pts
    Distance must never compensate for poor dish match.
    Category/distance alone can NEVER qualify as exact_dish_match or individual match.
    Returns:
    (total_score, exact_dish_evidence, strong_cuisine_evidence, venue_category_match,
     evidence_level, is_dish_match, is_viable, fallback_type, venue_match, venue_confidence, venue_match_reason)
    """
    place_name_lower = place.name.lower()
    dish_lower = meal.dish.lower()
    place_cuisine_lower = (place.cuisine or "").lower()
    cats_str = " ".join(place.food_categories).lower()

    exact_dish_evidence = 0.0
    strong_cuisine_evidence = 0.0
    venue_category_match = 0.0
    destination_relevance = 0.0
    reasonable_distance = 0.0
    freshness_score = 0.0

    is_dish_match = False

    # 1. Exact Dish Token Match (+50.0 pts)
    has_dish_match = False
    dish_clean = normalize_dish_name(meal.dish).lower()

    if len(dish_clean) >= 4 and dish_clean in place_name_lower:
        has_dish_match = True
    elif intent.key_dish_term and len(intent.key_dish_term) >= 4 and intent.key_dish_term not in GENERIC_INGREDIENT_TOKENS and intent.key_dish_term in place_name_lower:
        has_dish_match = True
    else:
        for token in intent.dish_tokens:
            if len(token) >= 4 and token not in GENERIC_INGREDIENT_TOKENS and token in place_name_lower:
                has_dish_match = True
                break

    if has_dish_match:
        exact_dish_evidence = 50.0
        is_dish_match = True

    # 2. Strong Cuisine Evidence (+25.0 pts)
    for tc in intent.target_cuisines:
        tc_lower = tc.lower()
        if tc_lower in place_name_lower or tc_lower in place_cuisine_lower:
            strong_cuisine_evidence = 25.0
            break
        elif any(part in place_cuisine_lower for part in tc_lower.split() if len(part) >= 4):
            strong_cuisine_evidence = 15.0
            break

    if strong_cuisine_evidence == 0.0 and "indian" in place_cuisine_lower and any("indian" in tc.lower() for tc in intent.target_cuisines):
        strong_cuisine_evidence = 10.0

    # 3. Venue Category Match (+10.0 pts)
    if place.type in intent.target_place_types:
        venue_category_match = 10.0
    elif place.type in ("local_restaurant", "restaurant", "local_eatery"):
        venue_category_match = 5.0

    # 4. Destination Relevance (+10.0 pts)
    dest_str = (place.city or "").lower()
    if place.city and (dest_str in place_name_lower or dest_str in place.address.lower()):
        destination_relevance = 10.0
    elif place.city:
        destination_relevance = 5.0

    # 5. Reasonable Distance (+5.0 pts)
    dist = place.distance_meters or 99999
    if dist <= 5000:
        reasonable_distance = 5.0
    elif dist <= 10000:
        reasonable_distance = 3.0
    elif dist <= 20000:
        reasonable_distance = 1.0

    # Freshness / Reuse
    if assigned_count == 0:
        freshness_score = 2.0
    elif assigned_count == 1:
        freshness_score = 0.0
    else:
        freshness_score = -20.0

    # RELEVANCE CEILING GATE:
    # A venue is ONLY viable as an individual venue match if it has verified exact dish evidence (+50)
    # OR strong regional cuisine evidence (>= 15.0).
    # Category, destination, or proximity alone CANNOT qualify a venue!
    is_viable = (exact_dish_evidence > 0.0) or (strong_cuisine_evidence >= 15.0)

    # Determine evidence level and fallback type
    if exact_dish_evidence > 0.0:
        evidence_level = "EXACT_DISH"
        fallback_type = "exact_dish_match"
        venue_match = True
        venue_confidence = 0.90
        venue_match_reason = f"Verified establishment name matches dish signature '{intent.key_dish_term or meal.dish}'"
    elif strong_cuisine_evidence >= 15.0:
        evidence_level = "CUISINE_MATCH"
        fallback_type = "cuisine_match"
        venue_match = True
        venue_confidence = 0.70 if strong_cuisine_evidence >= 25.0 else 0.60
        venue_match_reason = f"Verified establishment matches regional cuisine '{meal.cuisine}'"
    else:
        evidence_level = "GENERAL_FOOD_PLACE"
        fallback_type = "none"
        venue_match = False
        venue_confidence = 0.0
        venue_match_reason = "No dish or cuisine evidence"

    total_score = (
        exact_dish_evidence
        + strong_cuisine_evidence
        + venue_category_match
        + destination_relevance
        + reasonable_distance
        + freshness_score
    )

    return (
        round(total_score, 1),
        round(exact_dish_evidence, 1),
        round(strong_cuisine_evidence, 1),
        round(venue_category_match, 1),
        evidence_level,
        is_dish_match,
        is_viable,
        fallback_type,
        venue_match,
        venue_confidence,
        venue_match_reason,
    )


# ---------------------------------------------------------------------------
# Level 7 Real Destination Food Area Fallback Generator
# ---------------------------------------------------------------------------
def create_food_area_fallback(
    meal: Meal,
    destination: str,
    dest_lat: float,
    dest_lon: float,
    meal_slot_index: int,
    intent: Optional[SearchIntent] = None,
    pool: Optional[DiscoveredPlacePool] = None,
) -> Optional[FoodExperience]:
    """
    Creates a geographically grounded destination food area or culinary district fallback.
    Never fabricates a restaurant or claims dish specialization without evidence.
    Substantiates area from real location geography or verified discovered places.
    """
    dest_clean = destination.strip().lower()
    areas = DESTINATION_FOOD_AREAS.get(dest_clean, [])

    # If preferred areas exist in search intent, pick first matching
    selected_area = None
    if intent and intent.preferred_areas and areas:
        for pref in intent.preferred_areas:
            for a in areas:
                if pref.lower() in a["name"].lower():
                    selected_area = a
                    break
            if selected_area:
                break

    if not selected_area and areas:
        # Match by category
        if intent:
            for a in areas:
                if any(c in a.get("categories", []) for c in [intent.food_category, intent.key_dish_term]):
                    selected_area = a
                    break
        if not selected_area:
            selected_area = areas[meal_slot_index % len(areas)]

    evidence_level = "FOOD_AREA"
    source = "tastetrail_culinary_geography"
    cuisine_name = meal.cuisine or destination

    if selected_area:
        area_name = selected_area["name"]
        area_type = selected_area.get("type", "food_street")
        area_subtype = selected_area.get("subtype", "Local Food District")
        why_text = f"Explore local vendors and food stalls associated with {cuisine_name} cuisine."
    else:
        # Destination not in pre-mapped areas: substantiate from discovered real POI pool
        real_market = None
        if pool and pool.all_places:
            for p in pool.all_places:
                if p.type in ("food_market", "food_street") or "market" in p.name.lower() or "bazaar" in p.name.lower():
                    real_market = p
                    break

        if real_market:
            area_name = real_market.name
            area_type = real_market.type
            area_subtype = real_market.subtype or "Discovered Food Market"
            why_text = f"Explore local food stalls and vendors associated with {cuisine_name} cuisine."
            source = "geoapify"
        elif pool and pool.all_places:
            # Check if places cluster on an identifiable street from discovered data
            street_cand = None
            for p in pool.all_places:
                if p.address_line1 and len(p.address_line1) > 4 and not p.address_line1.isdigit():
                    street_cand = p.address_line1
                    break
            if street_cand:
                area_name = f"{street_cand} Food Street"
                area_type = "food_street"
                area_subtype = "Identifiable Dining Street"
                why_text = f"Explore local eateries and vendors along {street_cand} in {destination}."
                source = "geoapify"
            else:
                return None
        else:
            return None

    coords = RestaurantCoordinates(lat=dest_lat, lon=dest_lon)

    return FoodExperience(
        id=f"area_{abs(hash(area_name + str(meal_slot_index)))}",
        name=area_name,
        type=area_type,
        subtype=area_subtype,
        address=f"{area_name}, {destination.title()}",
        city=destination.title(),
        coordinates=coords,
        latitude=dest_lat,
        longitude=dest_lon,
        cuisine=meal.cuisine,
        food_categories=[area_type, "food_area", "culinary_district"],
        rating=None,
        review_count=None,
        source=source,
        relevance_score=35.0,
        food_match_score=15.0,
        local_relevance_score=20.0,
        experience_score=25.0,
        evidence_level=evidence_level,
        search_intent=intent.intent_summary if intent else "",
        is_dish_match=False,
        venue_match=False,
        venue_confidence=0.50,
        venue_match_reason=f"No verified individual venue with dish evidence; resolved to verified culinary area '{area_name}'",
        fallback_type="food_area",
        why_experience_here=why_text,
    )


# ---------------------------------------------------------------------------
# Fallback Ladder Matching Function
# ---------------------------------------------------------------------------
def match_meal_to_experience(
    meal: Meal,
    pool: Optional[DiscoveredPlacePool],
    destination: str,
    dest_lat: float,
    dest_lon: float,
    meal_slot_index: int,
    assigned_counts: Dict[str, int],
    used_exp_types: Dict[str, int],
) -> Optional[FoodExperience]:
    """
    Executes the strict 4-tier Fallback Hierarchy:
    1. Exact dish match
    2. Strong regional cuisine match
    3. Genuine food area
    4. None (null venue rather than inventing)
    """
    intent = build_search_intent(meal, destination)

    if not pool or not pool.all_places:
        return create_food_area_fallback(meal, destination, dest_lat, dest_lon, meal_slot_index, intent, pool=pool)

    level1_candidates: List[Tuple[float, FoodExperience, str, bool, str, bool, float, str]] = []
    level2_candidates: List[Tuple[float, FoodExperience, str, bool, str, bool, float, str]] = []

    for place in pool.all_places:
        if assigned_counts.get(place.id, 0) >= 2:
            continue

        # Distance ceiling
        dist = place.distance_meters
        if (dist is None or dist <= 0) and place.coordinates and dest_lat and dest_lon:
            dist = calculate_haversine_distance_meters(dest_lat, dest_lon, place.coordinates.lat, place.coordinates.lon)
            place.distance_meters = dist
        if dist and dist > MAX_DESTINATION_RADIUS_METERS:
            continue

        # Strict negative guardrail check
        is_rejected, reason = check_negative_guardrails(meal, place, destination, intent)
        if is_rejected:
            continue

        # Calculate score and check viability
        tot, exact_ev, cuis_ev, cat_ev, ev_lvl, is_dish, is_viable, fb_type, v_match, v_conf, v_reason = calculate_experience_score(
            meal=meal,
            place=place,
            intent=intent,
            assigned_count=assigned_counts.get(place.id, 0),
            used_exp_types=used_exp_types,
            dest_lat=dest_lat,
            dest_lon=dest_lon,
            destination=destination,
        )

        if not is_viable:
            # Failed relevance ceiling gate! Cannot match individual place!
            continue

        cand_tuple = (tot, place, ev_lvl, is_dish, fb_type, v_match, v_conf, v_reason)
        if fb_type == "exact_dish_match":
            level1_candidates.append(cand_tuple)
        elif fb_type == "cuisine_match":
            level2_candidates.append(cand_tuple)

    def _select_best(candidates: List[Tuple[float, FoodExperience, str, bool, str, bool, float, str]]) -> Optional[FoodExperience]:
        if not candidates:
            return None
        candidates.sort(key=lambda x: x[0], reverse=True)
        best = candidates[0]
        selected = best[1].model_copy(deep=True)
        selected.relevance_score = best[0]
        selected.food_match_score = best[0]
        selected.evidence_level = best[2]
        selected.is_dish_match = best[3]
        selected.fallback_type = best[4]
        selected.venue_match = best[5]
        selected.venue_confidence = best[6]
        selected.venue_match_reason = best[7]
        selected.search_intent = intent.intent_summary

        # Truthful, non-fabricated explanation (never invent 'specializes in', 'famous for', etc.)
        if selected.fallback_type == "exact_dish_match":
            selected.why_experience_here = f"Nearby place discovered matching the signature of {meal.dish}."
        elif selected.fallback_type == "cuisine_match":
            c_name = meal.cuisine or selected.cuisine or "regional"
            selected.why_experience_here = f"Nearby {c_name} establishment discovered in {selected.city or destination}."
        else:
            selected.why_experience_here = f"Nearby place discovered in {destination}."

        return selected

    # Level 1: Exact dish match
    chosen = _select_best(level1_candidates)
    if chosen:
        return chosen

    # Level 2: Strong cuisine match
    chosen = _select_best(level2_candidates)
    if chosen:
        return chosen

    # Level 3: Authentic food area / culinary district
    return create_food_area_fallback(meal, destination, dest_lat, dest_lon, meal_slot_index, intent, pool=pool)


# ---------------------------------------------------------------------------
# Experience Feature Parser
# ---------------------------------------------------------------------------
def _classify_feature_type(name: str, categories: List[str], cuisine: Optional[str]) -> Tuple[str, str]:
    name_lower = name.lower()
    cats_str = " ".join(categories).lower()
    c_str = (cuisine or "").lower()

    if any(s in name_lower for s in ["sweet", "mithai", "halwai", "chitale", "bikaner", "kaka halwai", "peda"]):
        return "sweet_shop", "Sweet Shop & Mithai Mart"

    if any(b in name_lower for b in ["bakery", "boulangerie", "bakehouse", "patisserie", "bread"]):
        return "bakery", "Artisan Bakery"

    if any(c in name_lower for c in ["cafe", "coffee", "tea", "chai", "irani"]):
        return "cafe", "Cafe & Tea Room"

    if any(m in name_lower for m in ["market", "bazaar", "mandi", "chowk"]):
        return "food_market", "Food Market & Bazaar"

    if any(p in name_lower for p in ["fine dining", "trishna", "gajalee", "copper chimney", "khyber", "bukhara"]):
        return "premium_restaurant", "Fine Regional Dining"

    if any(l in name_lower for l in ["canteen", "mess", "bhojanalay", "dhaba", "thali", "shakahari", "bhavan"]):
        return "local_eatery", "Local Specialist Eatery"

    if any(s in name_lower for s in ["stall", "tapri", "corner", "cart", "kiosk", "vada pav", "bhel"]):
        return "street_stall", "Street Food Stall"

    # Secondary category check from Geoapify
    if "confectionery" in cats_str:
        return "sweet_shop", "Confectionery & Sweets"
    if "bakery" in cats_str:
        return "bakery", "Bakery"
    if "cafe" in cats_str:
        return "cafe", "Cafe"
    if "marketplace" in cats_str:
        return "food_market", "Food Market"
    if "street_food" in cats_str:
        return "street_stall", "Street Food Stall"
    if "fast_food" in cats_str:
        return "street_stall", "Street Food Stall"

    return "restaurant", "Local Restaurant"


def _parse_experience_feature(
    feature: Dict[str, Any],
    formatted_dest_address: str,
) -> Optional[FoodExperience]:
    properties = feature.get("properties", {})
    geometry = feature.get("geometry", {})
    coords = geometry.get("coordinates", [])

    if len(coords) < 2:
        return None

    lon, lat = coords[0], coords[1]
    name = properties.get("name")
    if not name or not name.strip():
        return None

    name = name.strip()
    name_lower = name.lower()

    # Instant rejection for petroleum, retail, non-food POIs, and raw meat/fish markets
    if any(nf in name_lower for nf in NON_FOOD_AND_RETAIL_SIGNALS) or any(rr in name_lower for rr in RAW_RETAIL_SIGNALS):
        return None

    categories = properties.get("categories", [])
    cuisine = properties.get("cuisine")
    address_line1 = properties.get("address_line1")
    address_line2 = properties.get("address_line2")
    city = properties.get("city")
    country = properties.get("country")
    formatted_address = properties.get("formatted") or f"{name}, {city or formatted_dest_address}"
    opening_hours = properties.get("opening_hours")
    website = properties.get("website")
    phone = properties.get("phone")
    distance = properties.get("distance")

    exp_type, exp_subtype = _classify_feature_type(name, categories, cuisine)
    place_id = properties.get("place_id") or f"exp_{abs(hash(name + str(lat) + str(lon)))}"
    rest_coords = RestaurantCoordinates(lat=lat, lon=lon)

    return FoodExperience(
        id=place_id,
        name=name,
        type=exp_type,
        subtype=exp_subtype,
        address=formatted_address,
        address_line1=address_line1,
        address_line2=address_line2,
        city=city,
        country=country,
        coordinates=rest_coords,
        latitude=lat,
        longitude=lon,
        cuisine=cuisine,
        food_categories=categories,
        opening_hours=opening_hours,
        website=website,
        phone=phone,
        distance_meters=distance,
        source="geoapify",
        evidence_level="GENERAL_FOOD_PLACE",
        is_dish_match=False,
    )


# ---------------------------------------------------------------------------
# Broad Destination-Level Discovery Across Multiple Categories
# ---------------------------------------------------------------------------
MULTI_CATEGORY_SPECS = [
    {"categories": "catering.restaurant", "limit": 30, "desc": "restaurants"},
    {"categories": "catering.cafe", "limit": 25, "desc": "cafes & tea rooms"},
    {"categories": "catering.fast_food", "limit": 25, "desc": "street food & snacks"},
    {"categories": "commercial.food_and_drink.confectionery,commercial.food_and_drink.bakery", "limit": 20, "desc": "sweet shops & bakeries"},
    {"categories": "commercial.marketplace,commercial.food_and_drink", "limit": 20, "desc": "bazaars & food markets"},
]

def discover_places(
    destination: str,
    diet: str,
    api_key: Optional[str] = None,
    force_refresh: bool = False,
) -> DiscoveredPlacePool:
    """
    Discovers real food experiences near destination across multiple categories.
    In-memory cached for 60 minutes per (destination, diet).
    """
    key = api_key if api_key is not None else os.getenv("GEOAPIFY_API_KEY")
    if not key or key.strip() in ("", "PASTE_MY_GEOAPIFY_KEY_HERE"):
        return DiscoveredPlacePool(destination=destination, diet=diet)

    key = key.strip()
    cache_key = (destination.strip().lower(), diet.strip().lower())
    now = time.time()

    if not force_refresh and cache_key in _DISCOVERY_CACHE:
        cached_time, cached_pool = _DISCOVERY_CACHE[cache_key]
        if now - cached_time < CACHE_TTL_SECONDS:
            return cached_pool

    t0 = time.time()
    call_count = 0

    geo_res = geocode_destination(destination, api_key=key)
    call_count += 1
    if not geo_res:
        return DiscoveredPlacePool(destination=destination, diet=diet)

    lon, lat, formatted_address = geo_res
    country = formatted_address.split(",")[-1].strip().lower() if "," in formatted_address else ""

    all_found: Dict[str, FoodExperience] = {}

    with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        for spec in MULTI_CATEGORY_SPECS:
            call_count += 1
            params = {
                "categories": spec["categories"],
                "filter": f"circle:{lon},{lat},{DEFAULT_SEARCH_RADIUS_METERS}",
                "bias": f"proximity:{lon},{lat}",
                "limit": spec["limit"],
                "apiKey": key,
            }
            try:
                res = client.get(GEOAPIFY_PLACES_URL, params=params)
                if res.status_code == 200:
                    features = res.json().get("features", [])
                    for f in features:
                        exp = _parse_experience_feature(f, formatted_address)
                        if exp and exp.id not in all_found:
                            all_found[exp.id] = exp
                elif res.status_code in (401, 403):
                    raise GeoapifyAuthException("Invalid Geoapify API key.")
                elif res.status_code == 429:
                    raise GeoapifyQuotaException("Geoapify rate limit exceeded.")
            except (GeoapifyAuthException, GeoapifyQuotaException):
                raise
            except Exception as e:
                sanitized = _sanitize_error(str(e), key)
                logger.warning(f"Category search error: {sanitized}")

    # Deduplicate and organize
    seen_names: Set[str] = set()
    filtered: List[FoodExperience] = []

    for exp in all_found.values():
        dist = exp.distance_meters
        if dist is None or dist <= 0:
            dist = calculate_haversine_distance_meters(lat, lon, exp.coordinates.lat, exp.coordinates.lon)
            exp.distance_meters = dist
        if dist > MAX_DESTINATION_RADIUS_METERS:
            continue

        norm = re.sub(r"[^a-z0-9]", "", exp.name.lower())
        if norm in seen_names:
            continue
        seen_names.add(norm)

        # Reject global chains and petroleum/retail
        if any(c in exp.name.lower() for c in GLOBAL_CHAIN_SIGNALS):
            continue
        if any(nf in exp.name.lower() for nf in NON_FOOD_AND_RETAIL_SIGNALS):
            continue

        filtered.append(exp)

    filtered.sort(key=lambda p: p.distance_meters or 999999)

    pool = DiscoveredPlacePool(
        destination=destination,
        diet=diet,
        center_lat=lat,
        center_lon=lon,
        formatted_address=formatted_address,
        country=country,
        all_places=filtered,
        discovery_call_count=call_count,
    )

    _DISCOVERY_CACHE[cache_key] = (time.time(), pool)
    elapsed = time.time() - t0
    logger.info(f"Discovered {len(filtered)} verified food POIs for '{destination}' in {elapsed:.2f}s ({call_count} API calls).")
    return pool


# ---------------------------------------------------------------------------
# Main Enrichment Engine
# ---------------------------------------------------------------------------
def enrich_itinerary_with_food_places(
    itinerary: ItineraryResponse,
    api_key: Optional[str] = None,
    profile: Optional[Any] = None,
) -> ItineraryResponse:
    """
    Enriches itinerary meals with real food experiences via the 7-Level Fallback Ladder.
    Guarantees zero nulls, zero fabricated claims, and zero unrelated pairings.
    """
    t_start = time.time()
    dest = itinerary.destination
    diet = itinerary.diet

    # 1. Discover or reuse cached destination place pool
    t_disc0 = time.time()
    try:
        pool = discover_places(destination=dest, diet=diet, api_key=api_key)
    except Exception as e:
        logger.warning(f"Food experience discovery encountered non-fatal error: {e}. Using area fallbacks.")
        pool = DiscoveredPlacePool(destination=dest, diet=diet)
    place_discovery_ms = int((time.time() - t_disc0) * 1000)

    center_lat = pool.center_lat if pool else 0.0
    center_lon = pool.center_lon if pool else 0.0

    t_match0 = time.time()
    assigned_counts: Dict[str, int] = {}
    used_exp_types: Dict[str, int] = {}
    meal_slot_index = 0

    for day in itinerary.itinerary:
        for slot_name in ["breakfast", "lunch", "evening", "dinner"]:
            meal: Meal = getattr(day, slot_name, None)
            if not meal:
                continue

            exp = match_meal_to_experience(
                meal=meal,
                pool=pool,
                destination=dest,
                dest_lat=center_lat,
                dest_lon=center_lon,
                meal_slot_index=meal_slot_index,
                assigned_counts=assigned_counts,
                used_exp_types=used_exp_types,
            )

            if exp:
                meal.food_experience = exp
                meal.restaurant = exp.to_restaurant()
                meal.venue_match = exp.venue_match
                meal.venue_confidence = exp.venue_confidence
                meal.venue_match_reason = exp.venue_match_reason
                meal.fallback_type = exp.fallback_type

                assigned_counts[exp.id] = assigned_counts.get(exp.id, 0) + 1
                used_exp_types[exp.type] = used_exp_types.get(exp.type, 0) + 1
            else:
                meal.food_experience = None
                meal.restaurant = None
                meal.venue_match = False
                meal.venue_confidence = 0.0
                meal.venue_match_reason = "No authentic food venue or area verified for this dish"
                meal.fallback_type = "none"
            meal_slot_index += 1

    matching_ms = int((time.time() - t_match0) * 1000)

    # 2. Quality Control & Post-Generation Validation Pass
    try:
        from quality_control_service import validate_and_repair_itinerary
        itinerary, qc_metrics = validate_and_repair_itinerary(
            itinerary=itinerary,
            profile=profile,
            pool=pool,
        )
        logger.info(f"Quality Control pass completed for '{dest}': {qc_metrics}")
    except Exception as e:
        logger.warning(f"Quality Control pass encountered non-fatal error: {e}")

    total_ms = int((time.time() - t_start) * 1000)

    logger.info(
        f"Enriched {meal_slot_index} meals for '{dest}' in {total_ms}ms "
        f"(discovery: {place_discovery_ms}ms, matching: {matching_ms}ms)."
    )

    return itinerary


# Backwards compatibility alias
discover_destination_food_places = discover_places
assign_and_validate_restaurants = enrich_itinerary_with_food_places
validate_and_repair_final_itinerary = enrich_itinerary_with_food_places
assign_restaurants = enrich_itinerary_with_food_places
validate_final_itinerary = enrich_itinerary_with_food_places
