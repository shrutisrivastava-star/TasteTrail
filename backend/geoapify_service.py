import logging
import math
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple
import httpx

from models import (
    DayItinerary,
    ItineraryResponse,
    Meal,
    Restaurant,
    RestaurantCoordinates,
    RestaurantSearchResponse,
)

logger = logging.getLogger("tastetrail.geoapify")

GEOAPIFY_GEOCODE_URL = "https://api.geoapify.com/v1/geocode/search"
GEOAPIFY_PLACES_URL = "https://api.geoapify.com/v2/places"
DEFAULT_SEARCH_RADIUS_METERS = 15000  # 15 km radius around destination center
MAX_DESTINATION_RADIUS_METERS = 25000  # 25 km hard ceiling for city matching
DEFAULT_SEARCH_LIMIT = 20
REQUEST_TIMEOUT_SECONDS = 15.0

# Stop words to avoid false positive cuisine token matches
STOP_WORDS = {
    "food", "street", "snack", "snacks", "style", "authentic", "local", "traditional",
    "cuisine", "cuisines", "dishes", "dish", "regional", "specialty", "specialties",
    "market", "counter", "stall", "dining", "eating", "taste", "best", "classic",
    "gourmet", "diner", "house", "corner", "express", "kitchen", "table", "plate",
    "pure", "fresh", "hot", "famous", "special", "great", "world",
}

# Major cuisine clusters for compatibility and clash detection
CUISINE_CLUSTERS: Dict[str, Dict[str, Any]] = {
    "indian": {
        "destinations": [
            "mumbai", "delhi", "bengaluru", "bangalore", "chennai", "kolkata",
            "hyderabad", "jaipur", "pune", "ahmedabad", "goa", "kerala", "lucknow",
            "varanasi", "amritsar", "agra", "udaipur", "kochi",
        ],
        "keywords": [
            "indian", "maharashtrian", "punjabi", "south indian", "north indian",
            "mughlai", "bengali", "gujarati", "kerala", "rajasthani", "chettinad",
            "chaat", "tandoori", "goan", "parsi", "hyderabadi", "kashmiri", "awadhi",
            "dosa", "biryani", "thali", "pav", "roti", "curry", "mithai", "chai", "lassi",
        ],
        "geo_tags": ["indian", "south_indian", "north_indian", "mughlai", "punjabi", "gujarati"],
    },
    "japanese": {
        "destinations": ["tokyo", "kyoto", "osaka", "sapporo", "fukuoka", "yokohama", "nagoya", "hiroshima"],
        "keywords": [
            "japanese", "sushi", "ramen", "izakaya", "tempura", "udon", "yakitori",
            "soba", "kaiseki", "shitamachi", "tonkatsu", "bento", "donburi", "matcha",
        ],
        "geo_tags": ["japanese", "sushi", "ramen", "asian"],
    },
    "french": {
        "destinations": ["paris", "lyon", "marseille", "nice", "bordeaux", "strasbourg", "toulouse"],
        "keywords": [
            "french", "bistro", "brasserie", "parisian", "bistronomy", "provencal",
            "creperie", "croissant", "patisserie", "boulangerie", "alsatian", "baguette",
        ],
        "geo_tags": ["french", "bistro", "crepe"],
    },
    "italian": {
        "destinations": ["rome", "milan", "florence", "venice", "naples", "bologna", "turin", "palermo"],
        "keywords": [
            "italian", "pasta", "pizza", "trattoria", "risotto", "gelato", "tuscan",
            "neapolitan", "roman", "sicilian", "osteria",
        ],
        "geo_tags": ["italian", "pizza", "pasta"],
    },
    "thai": {
        "destinations": ["bangkok", "chiang mai", "phuket", "pattaya", "krabi"],
        "keywords": ["thai", "bangkok", "isan", "pad thai", "tom yum", "som tum"],
        "geo_tags": ["thai", "asian"],
    },
    "chinese": {
        "destinations": ["beijing", "shanghai", "hong kong", "guangzhou", "chengdu", "taipei"],
        "keywords": ["chinese", "cantonese", "sichuan", "dim sum", "dumpling", "shanghai", "beijing", "taiwanese"],
        "geo_tags": ["chinese", "asian"],
    },
    "korean": {
        "destinations": ["seoul", "busan", "incheon"],
        "keywords": ["korean", "bbq", "kimchi", "seoul", "bibimbap", "k-food"],
        "geo_tags": ["korean", "asian"],
    },
    "mexican": {
        "destinations": ["mexico city", "oaxaca", "cancun", "guadalajara"],
        "keywords": ["mexican", "taco", "oaxacan", "taqueria", "burrito"],
        "geo_tags": ["mexican", "latin_american", "tex-mex"],
    },
    "middle_eastern": {
        "destinations": ["dubai", "istanbul", "beirut", "cairo", "marrakech", "amman"],
        "keywords": ["middle eastern", "lebanese", "turkish", "kebab", "shawarma", "persian", "mediterranean", "arab", "falafel"],
        "geo_tags": ["middle_eastern", "turkish", "lebanese", "kebab"],
    },
    "american": {
        "destinations": ["new york", "chicago", "los angeles", "san francisco", "austin", "new orleans"],
        "keywords": ["american", "burger", "steakhouse", "bbq", "diner"],
        "geo_tags": ["american", "burger", "steak_house"],
    },
    "vietnamese": {
        "destinations": ["hanoi", "ho chi minh", "da nang", "saigon"],
        "keywords": ["vietnamese", "pho", "banh mi", "saigon", "hanoi"],
        "geo_tags": ["vietnamese", "asian"],
    },
}

METRO_SUBURBS = {
    "mumbai": ["mumbai", "thane", "navi mumbai", "chembur", "bandra", "andheri", "dadar", "borivali", "colaba", "juhu", "kurla"],
    "pune": ["pune", "pcmc", "pimpri", "chinchwad", "hadapsar", "kothrud", "baner", "wakad", "viman nagar", "hinjewadi", "camp", "deccan", "shivajinagar", "marunji"],
    "delhi": ["delhi", "new delhi", "noida", "gurgaon", "gurugram", "ghaziabad", "faridabad"],
    "tokyo": ["tokyo", "shinjuku", "shibuya", "minato", "chiyoda", "chuo", "taito", "ginza", "asakusa", "roppongi", "ueno"],
    "bangkok": ["bangkok", "phra nakhon", "sukhumvit", "bang rak", "dusit", "chatuchak", "thon buri"],
    "paris": ["paris", "ile-de-france", "montmartre", "le marais"],
}

OTHER_KNOWN_CITIES = [
    "mathura", "delhi", "mumbai", "pune", "bangalore", "bengaluru", "chennai", "kolkata",
    "hyderabad", "jaipur", "nashik", "nagpur", "ahmedabad", "surat", "agra", "lucknow",
    "varanasi", "indore", "bhopal", "patna", "chandigarh", "amritsar", "tokyo", "kyoto",
    "osaka", "paris", "london", "new york", "bangkok"
]

# Dietary violation keywords for dishes
MEAT_DISH_KEYWORDS = {
    "mutton", "chicken", "fish", "prawn", "prawns", "shrimp", "crab", "pork", "beef", "meat",
    "duck", "seafood", "bombil", "surmai", "pomfret", "kolambi", "koliwada", "sukka", "sukke",
    "rassa", "keema", "kheema", "seekh", "kebab", "kebabs", "bacon", "ham", "lard", "veal",
    "calamari", "squid", "chops", "gosht", "nihari", "haleem", "rogan josh"
}

PURE_VEG_VENUE_SIGNALS = {
    "pure veg", "pure-veg", "shakahari", "jain", "veg only", "vegetarian restaurant",
    "swadist veg", "sudha veg", "shree veg", "veg treat", "udipi", "udupi", "pure vegetarian",
    "satvik", "swaminarayan", "govinda"
}

DESSERT_DONUT_SIGNALS = {
    "donut", "doughnut", "mad over donuts", "mod", "dunkin", "krispy kreme",
    "ice cream", "gelato", "baskin robbins", "havmor", "naturals ice cream", "amul ice cream",
    "cream stone", "corner house", "waffle", "belgian waffle", "pastry", "cake", "cakes",
    "cupcake", "chocolatier", "chocolate", "chocolates", "juice bar", "bubble tea", "boba"
}

WESTERN_CHAINS_OR_CAFES = {
    "mcdonald's", "mcdonalds", "burger king", "kfc", "subway", "pizza hut", "domino's",
    "dominos", "wendy's", "taco bell", "starbucks", "café peter", "cafe peter", "peter's cafe",
    "costa coffee", "barista", "ccd", "cafe coffee day"
}

TRADITIONAL_SWEET_KEYWORDS = {
    "modak", "ukadiche modak", "puran poli", "gulab jamun", "halwa", "jalebi", "rasgulla",
    "kheer", "kulfi", "pedha", "peda", "basundi", "shrikhand", "sandesh", "laddu", "ladoo",
    "mithai", "sheera", "mysore pak", "barfi", "burfi"
}

INDIAN_SWEET_SHOP_SIGNALS = {
    "mithai", "sweets", "sweet mart", "sweet shop", "halwai", "kaka halwai", "chitale",
    "dairy", "bikaner", "bikanervala", "haldiram", "haldirams", "agarwal sweets", "mithaiwala"
}

SAVORY_MAIN_OR_SNACK_KEYWORDS = {
    "misal", "misal pav", "vada pav", "pav bhaji", "poha", "thali", "bhakri", "pithla",
    "dal", "curry", "biryani", "pulao", "dosa", "idli", "chole", "bhature", "kulcha",
    "naan", "roti", "paratha", "ramen", "udon", "soba", "sushi", "tempura", "yakitori",
    "tonkatsu", "pad thai", "tom yum", "som tum", "khao soi", "pizza", "pasta", "taco", "mutton"
}


class GeoapifyAuthException(Exception):
    """Raised when GEOAPIFY_API_KEY is missing, unauthorized, or invalid (HTTP 401/403)."""
    pass


class GeoapifyQuotaException(Exception):
    """Raised when Geoapify API rate limit or quota is exceeded (HTTP 429)."""
    pass


class GeoapifyServiceException(Exception):
    """Raised when Geoapify network, timeout, or upstream API error occurs."""
    pass


def _sanitize_error(error_msg: str, api_key: Optional[str]) -> str:
    """Ensure the raw API key is never leaked in log messages or exceptions."""
    if api_key and api_key in error_msg:
        return error_msg.replace(api_key, "[REDACTED]")
    return error_msg


def calculate_haversine_distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute haversine distance between two coordinates in meters."""
    R = 6371000.0  # Earth radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = math.sin(delta_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return R * c


def is_city_compatible(place_city: Optional[str], destination: str) -> bool:
    """Validate that restaurant's city belongs to destination or its metro area."""
    if not place_city:
        return True  # Fall back to haversine distance check
    c_clean = place_city.strip().lower()
    d_clean = destination.strip().lower()

    if d_clean in c_clean or c_clean in d_clean:
        return True

    for metro, suburbs in METRO_SUBURBS.items():
        if metro in d_clean:
            if any(s in c_clean for s in suburbs):
                return True
            for other_city in OTHER_KNOWN_CITIES:
                if other_city in c_clean and other_city not in suburbs and other_city != metro:
                    return False

    return False


def is_dish_non_veg(dish_name: str, cuisine: str, description: str) -> bool:
    """Detect if a dish contains meat, poultry, fish, or seafood."""
    text = f"{dish_name} {description}".lower()
    for kw in MEAT_DISH_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", text):
            if f"veg {kw}" in text or f"vegetarian {kw}" in text or f"paneer {kw}" in text or f"soya {kw}" in text:
                continue
            return True
    return False


def is_restaurant_pure_veg(place: Restaurant) -> bool:
    """Check if a restaurant explicitly identifies as pure vegetarian or vegan."""
    categories = [c.lower() for c in place.categories]
    name_lower = place.name.lower()
    cuis = (place.cuisine or "").lower()

    if any(sig in name_lower for sig in PURE_VEG_VENUE_SIGNALS):
        return True
    if "vegetarian" in categories or "vegan" in categories:
        if "catering.restaurant" in categories and not any(m in name_lower for m in ["non-veg", "non veg", "chicken", "mutton", "fish"]):
            return True
    if cuis == "vegetarian":
        return True
    return False


def check_hard_rejections(
    meal: Meal,
    place: Restaurant,
    destination: str,
    dest_lat: float,
    dest_lon: float,
) -> Tuple[bool, str]:
    """
    Check strict hard rejection rules before calculating scores.
    Returns (is_rejected: bool, rejection_reason: str).
    """
    # 1. Geographic Distance Ceiling Check
    dist = place.distance_meters
    if dist is None or dist <= 0:
        dist = calculate_haversine_distance_meters(dest_lat, dest_lon, place.coordinates.lat, place.coordinates.lon)

    if dist > MAX_DESTINATION_RADIUS_METERS:
        reason = f"destination_mismatch: distance {dist/1000:.1f}km exceeds {MAX_DESTINATION_RADIUS_METERS/1000:.0f}km city ceiling"
        logger.info(f"REJECT: dish='{meal.dish}' restaurant='{place.name}' reason={reason}")
        return True, reason

    # 2. Cross-City Mismatch Check
    if place.city and not is_city_compatible(place.city, destination):
        reason = f"destination_mismatch: restaurant city '{place.city}' incompatible with '{destination}'"
        logger.info(f"REJECT: dish='{meal.dish}' restaurant='{place.name}' reason={reason}")
        return True, reason

    # 3. Dietary Conflict: Non-veg dish vs Pure Veg restaurant
    dish_meat = is_dish_non_veg(meal.dish, meal.cuisine, meal.description)
    venue_veg = is_restaurant_pure_veg(place)
    if dish_meat and venue_veg:
        reason = f"dietary_conflict: non-vegetarian dish '{meal.dish}' cannot be matched to vegetarian venue '{place.name}'"
        logger.info(f"REJECT: dish='{meal.dish}' restaurant='{place.name}' reason={reason}")
        return True, reason

    # 4. Restaurant Type / Category Clash Check
    dish_lower = meal.dish.lower()
    name_lower = place.name.lower()
    cats_str = " ".join(c.lower() for c in place.categories)

    # Savory dish vs Donut / Dessert shop
    is_savory = any(kw in dish_lower for kw in SAVORY_MAIN_OR_SNACK_KEYWORDS)
    is_dessert_shop = any(sig in name_lower for sig in DESSERT_DONUT_SIGNALS) or any(sig in cats_str for sig in ["donut", "ice_cream", "dessert"])
    if is_savory and is_dessert_shop:
        reason = f"restaurant_type_conflict: savory dish '{meal.dish}' cannot match dessert/donut venue '{place.name}'"
        logger.info(f"REJECT: dish='{meal.dish}' restaurant='{place.name}' reason={reason}")
        return True, reason

    # Traditional sweet vs Generic Western Chain / Cafe (without sweet shop evidence)
    is_trad_sweet = any(kw in dish_lower for kw in TRADITIONAL_SWEET_KEYWORDS)
    is_western_chain = any(sig in name_lower for sig in WESTERN_CHAINS_OR_CAFES)
    has_sweet_evidence = any(sig in name_lower for sig in INDIAN_SWEET_SHOP_SIGNALS)
    if is_trad_sweet and is_western_chain and not has_sweet_evidence:
        reason = f"restaurant_type_conflict: traditional sweet '{meal.dish}' cannot match western cafe '{place.name}' without evidence"
        logger.info(f"REJECT: dish='{meal.dish}' restaurant='{place.name}' reason={reason}")
        return True, reason

    # Traditional regional dish vs Burger / Pizza chain
    is_burger_pizza_shop = any(kw in name_lower for kw in ["burger", "pizza", "subway", "mcdonald", "shake shack", "kfc", "taco bell", "domino"])
    is_burger_pizza_dish = "burger" in dish_lower or "pizza" in dish_lower
    if is_burger_pizza_shop and not is_burger_pizza_dish:
        reason = f"restaurant_type_conflict: traditional dish '{meal.dish}' cannot match burger/pizza venue '{place.name}'"
        logger.info(f"REJECT: dish='{meal.dish}' restaurant='{place.name}' reason={reason}")
        return True, reason

    # Japanese dish vs Indian restaurant
    is_japanese = any(kw in dish_lower for kw in ["ramen", "sushi", "tempura", "udon", "yakitori", "soba", "tonkatsu"]) or "japanese" in meal.cuisine.lower()
    is_indian_venue = any(kw in name_lower for kw in ["curry", "punjabi", "maharashtrian", "dhaba", "udupi", "swad", "darbar", "thali"]) or (place.cuisine and "indian" in place.cuisine.lower())
    if is_japanese and is_indian_venue and not ("japanese" in (place.cuisine or "").lower() or "asian" in cats_str):
        reason = f"cuisine_clash: Japanese dish '{meal.dish}' cannot match Indian venue '{place.name}'"
        logger.info(f"REJECT: dish='{meal.dish}' restaurant='{place.name}' reason={reason}")
        return True, reason

    return False, ""


def extract_food_search_concepts(dish: str, cuisine: str, destination: str) -> List[str]:
    """
    Extract high-precision food search terms for a given dish.
    e.g. 'Misal Pav' -> ['misal', 'misal pav']
         'Ukadiche Modak' -> ['modak', 'halwai', 'sweets']
         'Mutton with Bhakri' -> ['maratha', 'mutton', 'non veg']
    """
    d_clean = dish.lower().strip()
    c_clean = cuisine.lower().strip()
    concepts: List[str] = []

    if "misal" in d_clean:
        concepts.extend(["misal", "misal pav"])
    elif "modak" in d_clean:
        concepts.extend(["modak", "halwai", "sweets", "chitale"])
    elif "puran poli" in d_clean:
        concepts.extend(["puran poli", "sweets", "maharashtrian"])
    elif "mutton" in d_clean:
        concepts.extend(["maratha", "mutton", "non veg"])
    elif "vada pav" in d_clean or "wada pav" in d_clean:
        concepts.extend(["vada pav", "snacks"])
    elif "pav bhaji" in d_clean:
        concepts.extend(["pav bhaji"])
    elif "poha" in d_clean or "pohe" in d_clean:
        concepts.extend(["poha", "breakfast"])
    elif "thali" in d_clean:
        concepts.extend(["thali", "bhojanalaya", "dining hall"])
    elif "biryani" in d_clean:
        concepts.extend(["biryani"])
    elif "dosa" in d_clean or "idli" in d_clean:
        concepts.extend(["dosa", "south indian", "udupi"])
    elif "chole bhature" in d_clean:
        concepts.extend(["chole bhature", "punjabi"])
    elif "ramen" in d_clean:
        concepts.extend(["ramen"])
    elif "sushi" in d_clean:
        concepts.extend(["sushi"])
    elif "yakitori" in d_clean:
        concepts.extend(["yakitori"])
    elif "tempura" in d_clean:
        concepts.extend(["tempura"])
    elif "pad thai" in d_clean:
        concepts.extend(["pad thai"])
    elif "tom yum" in d_clean:
        concepts.extend(["tom yum"])
    elif "khao soi" in d_clean:
        concepts.extend(["khao soi"])
    else:
        clean_name = re.sub(r"\(.*?\)", "", d_clean)
        tokens = [t for t in re.findall(r"[a-z]{3,}", clean_name) if t not in STOP_WORDS]
        if tokens:
            concepts.append(tokens[0])
            if len(tokens) > 1:
                concepts.append(f"{tokens[0]} {tokens[1]}")

    return list(dict.fromkeys(concepts))


def evaluate_food_restaurant_evidence(
    meal: Meal,
    place: Restaurant,
    destination: str,
    dest_lat: float,
    dest_lon: float,
) -> Tuple[float, str, str]:
    """
    Calculate multi-factor confidence score and evidence level.
    Components:
    - food_match_score (0-40)
    - destination_score (0-15)
    - cuisine_score (0-20)
    - restaurant_type_score (0-15)
    - diet_score (0-10)
    - geographic_score (0-10)
    - metadata_score (0-5)
    Total possible: 115 pts.
    Evidence Levels: STRONG, MODERATE, WEAK, NONE.
    """
    dish_lower = meal.dish.lower()
    name_lower = place.name.lower()
    cats_str = " ".join(c.lower() for c in place.categories)
    cuis_str = (place.cuisine or "").lower()

    # 1. Food Match Score (0 to 40 pts)
    food_match_score = 0.0
    dish_tokens = [t for t in re.findall(r"[a-z]{3,}", dish_lower) if t not in STOP_WORDS]
    primary_token = dish_tokens[0] if dish_tokens else ""

    if primary_token and primary_token in name_lower:
        food_match_score = 40.0
    elif any(t in name_lower for t in dish_tokens):
        food_match_score = 30.0
    elif any(t in cats_str or t in cuis_str for t in dish_tokens):
        food_match_score = 35.0
    elif any(kw in dish_lower for kw in TRADITIONAL_SWEET_KEYWORDS) and any(sig in name_lower for sig in INDIAN_SWEET_SHOP_SIGNALS):
        food_match_score = 30.0
    elif "thali" in dish_lower and any(sig in name_lower for sig in ["thali", "bhojanalaya", "dining hall"]):
        food_match_score = 30.0
    elif "mutton" in dish_lower and any(sig in name_lower for sig in ["maratha", "mutton", "non veg", "khanaval"]):
        food_match_score = 30.0
    elif "biryani" in dish_lower and "biryani" in name_lower:
        food_match_score = 40.0
    elif any(kw in dish_lower for kw in ["pithla", "bhakri", "bharli vangi", "varan bhaat", "masale bhaat", "shev bhaji", "matki usal", "zunka", "alu chi bhaji", "kaju curry", "moongachi usal", "dal khichdi", "kadhi bhaat", "methi bhaji", "bhendi"]) and any(sig in name_lower for sig in ["thali", "bhojanalaya", "dining hall", "khanaval", "boarding", "hotel", "veg", "pure veg"]):
        food_match_score = 30.0
    elif any(kw in dish_lower for kw in ["poha", "pohe", "sabudana khichdi", "thalipeeth", "kothimbir vadi", "alu vadi", "dadpe pohe", "upma", "sheera", "puri bhaji", "ghavane"]) and any(sig in name_lower for sig in ["snack", "upahar", "bhuvan", "kendra", "tiffin", "cafe", "nasta", "nashta", "wada"]):
        food_match_score = 30.0
    elif any(kw in dish_lower for kw in ["mastani", "piyush", "solkadhi"]) and any(sig in name_lower for sig in ["mastani", "sujata", "dairy", "ice cream", "juice"]):
        food_match_score = 30.0
    elif any(kw in dish_lower for kw in ["bhel", "pani puri", "sev puri", "spdp", "chaat", "kachori"]) and any(sig in name_lower for sig in ["chaat", "bhel", "bhelpuri", "sweets", "fast food"]):
        food_match_score = 30.0
    elif any(kw in dish_lower for kw in ["ramen", "sushi", "udon", "soba", "tempura", "yakitori", "pad thai", "tom yum"]) and any(kw in name_lower or kw in cats_str or kw in cuis_str for kw in ["ramen", "sushi", "udon", "soba", "tempura", "yakitori", "thai", "noodle"]):
        food_match_score = 35.0

    # 2. Destination Score (0 to 15 pts)
    destination_score = 10.0
    if place.city and destination.lower() in place.city.lower():
        destination_score = 15.0

    # 3. Cuisine Score (0 to 20 pts)
    cuisine_score = 5.0
    meal_fam = None
    for fam, data in CUISINE_CLUSTERS.items():
        if any(kw in meal.cuisine.lower() for kw in data["keywords"]) or any(d in destination.lower() for d in data.get("destinations", [])):
            meal_fam = fam
            break

    place_fams = set()
    for fam, data in CUISINE_CLUSTERS.items():
        for tag in data["geo_tags"]:
            if tag in cats_str or tag in cuis_str:
                place_fams.add(fam)
        for kw in data["keywords"]:
            if kw in cuis_str or f" {kw} " in f" {name_lower} ":
                place_fams.add(fam)

    if meal_fam and meal_fam in place_fams:
        cuisine_score = 20.0
    elif any(t in cuis_str or t in name_lower for t in [meal.cuisine.lower(), "regional"]):
        cuisine_score = 18.0
    elif not place_fams:
        cuisine_score = 8.0

    # 4. Restaurant Type Score (0 to 15 pts)
    restaurant_type_score = 10.0
    m_lower = meal.meal_type.lower()
    if "breakfast" in m_lower or "snack" in m_lower or "evening" in m_lower:
        if any(c in cats_str for c in ["cafe", "fast_food", "bakery"]):
            restaurant_type_score = 15.0
    else:
        if "catering.restaurant" in cats_str:
            restaurant_type_score = 15.0

    # 5. Diet Score (0 to 10 pts)
    diet_score = 10.0

    # 6. Geographic Proximity Score (0 to 10 pts)
    dist = place.distance_meters
    if dist is None or dist <= 0:
        dist = calculate_haversine_distance_meters(dest_lat, dest_lon, place.coordinates.lat, place.coordinates.lon)
    
    if dist <= 5000:
        geographic_score = 10.0
    elif dist <= 10000:
        geographic_score = 7.0
    elif dist <= 20000:
        geographic_score = 4.0
    else:
        geographic_score = 1.0

    # 7. Metadata Completeness (0 to 5 pts)
    metadata_score = 0.0
    if place.phone:
        metadata_score += 2.0
    if place.website:
        metadata_score += 2.0
    if place.opening_hours:
        metadata_score += 1.0

    total_score = food_match_score + destination_score + cuisine_score + restaurant_type_score + diet_score + geographic_score + metadata_score

    # Determine Evidence Level (Phase 4G strictly hierarchical with mandatory food relevance)
    if food_match_score >= 30.0 and total_score >= 55.0:
        evidence_level = "STRONG"
    elif (food_match_score >= 20.0 or (cuisine_score >= 18.0 and food_match_score >= 10.0)) and total_score >= 65.0:
        evidence_level = "MODERATE"
    elif total_score >= 50.0:
        evidence_level = "WEAK"
    else:
        evidence_level = "NONE"

    explanation = (
        f"Total: {total_score:.1f} (FoodMatch: {food_match_score}, Dest: {destination_score}, "
        f"Cuisine: {cuisine_score}, Type: {restaurant_type_score}, Geo: {geographic_score}) -> {evidence_level}"
    )
    return total_score, evidence_level, explanation


def _parse_place_feature(feat: Dict[str, Any], default_address: str) -> Optional[Restaurant]:
    """Parse a single Geoapify Place feature into a normalized Restaurant model."""
    props = feat.get("properties", {})
    raw_name = props.get("name")
    if not raw_name or not str(raw_name).strip():
        return None

    name = str(raw_name).strip()
    p_lat = props.get("lat")
    p_lon = props.get("lon")
    if p_lat is None or p_lon is None:
        return None

    raw_datasource = props.get("datasource", {}).get("raw", {})
    catering = props.get("catering", {})

    raw_cuisine = catering.get("cuisine") or raw_datasource.get("cuisine")
    raw_opening_hours = props.get("opening_hours") or raw_datasource.get("opening_hours")
    raw_website = props.get("contact", {}).get("website") or raw_datasource.get("website")
    raw_phone = props.get("contact", {}).get("phone") or raw_datasource.get("phone")
    distance = props.get("distance")

    cuisine = str(raw_cuisine).strip() if raw_cuisine is not None else None
    opening_hours = str(raw_opening_hours).strip() if raw_opening_hours is not None else None
    website = str(raw_website).strip() if raw_website is not None else None
    phone = str(raw_phone).strip() if raw_phone is not None else None

    full_address = str(props.get("formatted") or props.get("address_line2") or default_address)
    place_id = str(props.get("place_id") or f"{p_lat}_{p_lon}")

    address_line1 = str(props.get("address_line1")).strip() if props.get("address_line1") is not None else None
    address_line2 = str(props.get("address_line2")).strip() if props.get("address_line2") is not None else None
    city = str(props.get("city")).strip() if props.get("city") is not None else None
    country = str(props.get("country")).strip() if props.get("country") is not None else None

    return Restaurant(
        id=place_id,
        name=name,
        address=full_address,
        address_line1=address_line1,
        address_line2=address_line2,
        city=city,
        country=country,
        coordinates=RestaurantCoordinates(lat=float(p_lat), lon=float(p_lon)),
        categories=props.get("categories", []),
        cuisine=cuisine,
        opening_hours=opening_hours,
        website=website,
        phone=phone,
        distance_meters=float(distance) if distance is not None else None,
        source="geoapify",
    )


def geocode_destination(
    destination: str,
    api_key: str,
    client: Optional[httpx.Client] = None,
) -> Optional[Tuple[float, float, str]]:
    """Geocode destination name into (lon, lat, formatted_address)."""
    params = {
        "text": destination.strip(),
        "format": "json",
        "limit": 1,
        "apiKey": api_key,
    }

    try:
        if client:
            response = client.get(GEOAPIFY_GEOCODE_URL, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
        else:
            with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as http_client:
                response = http_client.get(GEOAPIFY_GEOCODE_URL, params=params)

        if response.status_code in (401, 403):
            raise GeoapifyAuthException("Geoapify API key is invalid or unauthorized.")
        if response.status_code == 429:
            raise GeoapifyQuotaException("Geoapify API rate limit or credit quota exceeded.")
        if response.status_code >= 400:
            raise GeoapifyServiceException(f"Geoapify geocoding failed with HTTP {response.status_code}.")

        data = response.json()
        results = data.get("results", [])
        if not results:
            return None

        first = results[0]
        lon = float(first["lon"])
        lat = float(first["lat"])
        formatted = first.get("formatted", destination)
        return lon, lat, formatted

    except (GeoapifyAuthException, GeoapifyQuotaException, GeoapifyServiceException):
        raise
    except httpx.TimeoutException as te:
        raise GeoapifyServiceException("Geoapify geocoding request timed out.") from te
    except httpx.RequestError as re:
        sanitized = _sanitize_error(str(re), api_key)
        raise GeoapifyServiceException(f"Network error connecting to Geoapify: {sanitized}") from re
    except Exception as e:
        sanitized = _sanitize_error(str(e), api_key)
        raise GeoapifyServiceException(f"Unexpected error during geocoding: {sanitized}") from e


def search_restaurants(
    destination: str,
    query: Optional[str] = None,
    limit: int = DEFAULT_SEARCH_LIMIT,
    radius_meters: int = DEFAULT_SEARCH_RADIUS_METERS,
    api_key: Optional[str] = None,
) -> RestaurantSearchResponse:
    """Search for real restaurants in a destination using Geoapify Places API."""
    dest_cleaned = (destination or "").strip()
    if not dest_cleaned:
        raise ValueError("Destination cannot be empty or whitespace only.")

    key = api_key if api_key is not None else os.getenv("GEOAPIFY_API_KEY")
    if not key or key.strip() in ("", "PASTE_MY_GEOAPIFY_KEY_HERE"):
        raise GeoapifyAuthException("GEOAPIFY_API_KEY is not configured in backend/.env.")

    key = key.strip()
    query_cleaned = query.strip() if query and query.strip() else None
    capped_limit = max(1, min(50, limit))

    with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        geo_result = geocode_destination(dest_cleaned, key, client=client)
        if not geo_result:
            return RestaurantSearchResponse(
                destination=dest_cleaned,
                query=query_cleaned,
                total=0,
                restaurants=[],
            )

        lon, lat, formatted_address = geo_result

        places_params = {
            "categories": "catering.restaurant",
            "filter": f"circle:{lon},{lat},{radius_meters}",
            "bias": f"proximity:{lon},{lat}",
            "limit": capped_limit,
            "apiKey": key,
        }
        if query_cleaned:
            places_params["name"] = query_cleaned

        try:
            places_res = client.get(GEOAPIFY_PLACES_URL, params=places_params)
            if places_res.status_code in (401, 403):
                raise GeoapifyAuthException("Geoapify API key is invalid or unauthorized.")
            if places_res.status_code == 429:
                raise GeoapifyQuotaException("Geoapify API rate limit or credit quota exceeded.")
            if places_res.status_code >= 400:
                raise GeoapifyServiceException(f"Geoapify places search failed with HTTP {places_res.status_code}.")

            features = places_res.json().get("features", [])
        except (GeoapifyAuthException, GeoapifyQuotaException, GeoapifyServiceException):
            raise
        except httpx.TimeoutException as te:
            raise GeoapifyServiceException("Geoapify places search request timed out.") from te
        except httpx.RequestError as re:
            sanitized = _sanitize_error(str(re), key)
            raise GeoapifyServiceException(f"Network error connecting to Geoapify Places: {sanitized}") from re
        except Exception as e:
            sanitized = _sanitize_error(str(e), key)
            raise GeoapifyServiceException(f"Unexpected error during places search: {sanitized}") from e

    restaurants: List[Restaurant] = []
    for feat in features:
        rest = _parse_place_feature(feat, formatted_address)
        if rest:
            restaurants.append(rest)

    return RestaurantSearchResponse(
        destination=dest_cleaned,
        query=query_cleaned,
        total=len(restaurants),
        restaurants=restaurants,
    )


def enrich_itinerary_with_restaurants(
    itinerary: ItineraryResponse,
    api_key: Optional[str] = None,
) -> ItineraryResponse:
    """
    Phase 4F Verified Food ↔ Restaurant Matching Pipeline:
    1. Geocode destination once.
    2. Extract distinct food search concepts per meal.
    3. Query Geoapify with targeted food searches within strict geographic circle.
    4. Run hard rejection rules (city mismatch > 25km, diet conflicts, restaurant type conflicts).
    5. Evaluate multi-factor evidence (food relevance, destination, cuisine, type).
    6. Accept ONLY STRONG (score >= 55) or high-confidence MODERATE (score >= 70) matches.
    7. Weak or non-evidence candidates become restaurant = None.
    """
    key = api_key if api_key is not None else os.getenv("GEOAPIFY_API_KEY")
    if not key or key.strip() in ("", "PASTE_MY_GEOAPIFY_KEY_HERE"):
        logger.info("GEOAPIFY_API_KEY not configured. Keeping base culinary itinerary.")
        return itinerary

    key = key.strip()

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            geo_result = geocode_destination(itinerary.destination, key, client=client)
            if not geo_result:
                logger.info(f"Could not geocode destination '{itinerary.destination}'. Keeping base itinerary.")
                return itinerary

            lon, lat, formatted_address = geo_result

            # Extract unique food concepts across all itinerary meals
            meal_concepts_map: Dict[str, List[str]] = {}
            unique_search_terms: Set[str] = set()

            for day_plan in itinerary.itinerary:
                for slot_name in ["breakfast", "lunch", "evening", "dinner"]:
                    m: Meal = getattr(day_plan, slot_name, None)
                    if m and m.dish:
                        concepts = extract_food_search_concepts(m.dish, m.cuisine, itinerary.destination)
                        meal_concepts_map[f"{day_plan.day}_{slot_name}"] = concepts
                        for c in concepts[:2]:  # Limit top 2 search terms per meal to avoid quota burn
                            unique_search_terms.add(c)

            # Query Geoapify Places for targeted food terms with in-memory caching
            candidates_cache: Dict[str, List[Restaurant]] = {}
            for term in unique_search_terms:
                try:
                    p_params = {
                        "categories": "catering.restaurant,catering.fast_food,catering.cafe",
                        "filter": f"circle:{lon},{lat},{DEFAULT_SEARCH_RADIUS_METERS}",
                        "bias": f"proximity:{lon},{lat}",
                        "name": term,
                        "limit": 5,
                        "apiKey": key,
                    }
                    res = client.get(GEOAPIFY_PLACES_URL, params=p_params)
                    if res.status_code == 200:
                        feats = res.json().get("features", [])
                        parsed = []
                        for f in feats:
                            r = _parse_place_feature(f, formatted_address)
                            if r:
                                parsed.append(r)
                        candidates_cache[term] = parsed
                except Exception as query_err:
                    logger.warning(f"Error querying Geoapify for term '{term}': {query_err}")

            # Also query 1 regional cuisine pool as fallback for moderate matches
            regional_pool: List[Restaurant] = []
            try:
                p_params = {
                    "categories": "catering.restaurant",
                    "filter": f"circle:{lon},{lat},{DEFAULT_SEARCH_RADIUS_METERS}",
                    "bias": f"proximity:{lon},{lat}",
                    "limit": 20,
                    "apiKey": key,
                }
                res = client.get(GEOAPIFY_PLACES_URL, params=p_params)
                if res.status_code == 200:
                    for f in res.json().get("features", []):
                        r = _parse_place_feature(f, formatted_address)
                        if r:
                            regional_pool.append(r)
            except Exception as pool_err:
                logger.warning(f"Error querying regional pool: {pool_err}")

            assigned_ids: Set[str] = set()

            # Now evaluate every meal independently
            for day_plan in itinerary.itinerary:
                for slot_name in ["breakfast", "lunch", "evening", "dinner"]:
                    meal_slot: Meal = getattr(day_plan, slot_name, None)
                    if not meal_slot:
                        continue

                    concepts = meal_concepts_map.get(f"{day_plan.day}_{slot_name}", [])

                    # Gather candidate pool for this meal: targeted candidates first, then regional pool
                    candidate_pool: List[Restaurant] = []
                    seen_pool_ids: Set[str] = set()

                    for c in concepts:
                        for place in candidates_cache.get(c, []):
                            if place.id not in seen_pool_ids:
                                candidate_pool.append(place)
                                seen_pool_ids.add(place.id)

                    for place in regional_pool:
                        if place.id not in seen_pool_ids:
                            candidate_pool.append(place)
                            seen_pool_ids.add(place.id)

                    best_candidate: Optional[Restaurant] = None
                    best_score = -1.0
                    best_evidence = "NONE"

                    for candidate in candidate_pool:
                        if candidate.id in assigned_ids:
                            continue  # Deduplication

                        is_rejected, reason = check_hard_rejections(
                            meal=meal_slot,
                            place=candidate,
                            destination=itinerary.destination,
                            dest_lat=lat,
                            dest_lon=lon,
                        )
                        if is_rejected:
                            continue

                        score, evidence_level, explanation = evaluate_food_restaurant_evidence(
                            meal=meal_slot,
                            place=candidate,
                            destination=itinerary.destination,
                            dest_lat=lat,
                            dest_lon=lon,
                        )

                        # Strict acceptance filter:
                        # STRONG requires score >= 55
                        # MODERATE requires score >= 70
                        # WEAK / NONE are strictly rejected
                        if evidence_level == "STRONG" and score >= 55.0:
                            if score > best_score:
                                best_score = score
                                best_candidate = candidate
                                best_evidence = evidence_level
                        elif evidence_level == "MODERATE" and score >= 70.0:
                            if score > best_score:
                                best_score = score
                                best_candidate = candidate
                                best_evidence = evidence_level

                    if best_candidate:
                        meal_slot.restaurant = best_candidate
                        assigned_ids.add(best_candidate.id)
                        logger.info(
                            f"MATCH SUCCESS: Day {day_plan.day} {slot_name} '{meal_slot.dish}' -> "
                            f"'{best_candidate.name}' ({best_evidence}, score={best_score:.1f})"
                        )
                    else:
                        meal_slot.restaurant = None
                        logger.info(f"MATCH NULL: Day {day_plan.day} {slot_name} '{meal_slot.dish}' -> No verified match")

        return itinerary
    except Exception as e:
        sanitized = _sanitize_error(str(e), key)
        logger.warning(
            f"Graceful degradation: restaurant enrichment encountered error ({sanitized}). Returning base culinary itinerary."
        )
        return itinerary
