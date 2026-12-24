import re
import logging
from typing import Any, Dict, List, Optional, Set, Tuple
from models import DayItinerary, Meal

logger = logging.getLogger("tastetrail.diversity")

# Common food category keyword patterns
CATEGORY_PATTERNS = [
    ("breakfast_staple", [
        "poha", "upma", "idli", "dosa", "paratha", "croissant", "pancake", "waffle",
        "bagel", "oats", "congee", "onigiri", "omelette", "shioyaki", "tamagoyaki",
        "appam", "puri bhaji", "medu vada", "french toast", "toast", "porridge"
    ]),
    ("street_food", [
        "vada pav", "pav bhaji", "chaat", "pani puri", "sev puri", "bhel puri",
        "taco", "banh mi", "satay", "takoyaki", "kathi roll", "dabeli", "frankie",
        "street", "chaat", "aloo tikki", "shawarma", "chole bhature", "crepe"
    ]),
    ("thali_set_meal", [
        "thali", "set meal", "teishoku", "bento", "platter", "kaiseki",
        "combinaison", "combo", "complete meal", "banana leaf meal"
    ]),
    ("rice_dish", [
        "biryani", "pulao", "fried rice", "donburi", "paella", "risotto", "khichdi",
        "bibimbap", "nasi goreng", "curry rice", "pilaf"
    ]),
    ("noodle_dish", [
        "ramen", "udon", "soba", "pad thai", "pho", "chow mein", "hakka noodles",
        "spaghetti", "pasta", "yakisoba", "tsukemen", "laksa"
    ]),
    ("curry_stew", [
        "curry", "masala", "korma", "paneer", "dal", "daal", "sambar", "stew",
        "bouillabaisse", "goulash", "tagine", "butter chicken", "rogan josh", "vindaloo"
    ]),
    ("bread_based", [
        "naan", "roti", "kulcha", "parotta", "focaccia", "brioche", "baguette",
        "sandwich", "bun maska", "pizza", "flatbread", "puri"
    ]),
    ("soup_broth", [
        "soup", "broth", "miso", "rasam", "shorba", "gazpacho", "minestrone",
        "chowder", "consomme", "tom yum"
    ]),
    ("grilled_roasted", [
        "tandoori", "tikka", "kebab", "yakitori", "barbecue", "bbq", "grilled",
        "roasted", "asado", "skewer"
    ]),
    ("fried_crispy", [
        "tempura", "pakora", "bhajiya", "tonkatsu", "samosa", "fritter",
        "crispy", "calamari", "katsu"
    ]),
    ("bakery_pastry", [
        "bakery", "pastry", "croissant", "eclair", "pain au chocolat", "danish",
        "tart", "puff", "pie", "muffin", "scone"
    ]),
    ("dessert_sweet", [
        "dessert", "sweet", "halwa", "gulab jamun", "jalebi", "rasgulla", "kheer",
        "kulfi", "ice cream", "gelato", "wagashi", "taiyaki", "parfait", "creme brulee",
        "tiramisu", "mithai", "peda", "modak", "churros"
    ]),
    ("beverage", [
        "chai", "tea", "coffee", "lassi", "matcha", "shake", "cooler", "sharbat",
        "espresso", "cappuccino", "juice", "lemonade"
    ]),
    ("seafood", [
        "fish", "prawn", "crab", "lobster", "sushi", "sashimi", "unagi",
        "bombil", "surmai", "pomfret", "shrimp", "squid", "clam", "oyster"
    ]),
]

GENERIC_GLOBAL_FOODS = {
    "pizza", "burger", "french fries", "pasta", "hot dog", "club sandwich",
    "cheeseburger", "nuggets", "pepperoni pizza", "mac and cheese"
}

# Strict dietary violation keywords
DIET_VIOLATIONS = {
    "vegetarian": [
        "chicken", "beef", "pork", "mutton", "lamb", "fish", "prawn", "shrimp",
        "crab", "lobster", "seafood", "bacon", "ham", "veal", "duck", "gelatin"
    ],
    "vegan": [
        "chicken", "beef", "pork", "mutton", "lamb", "fish", "prawn", "shrimp",
        "crab", "seafood", "paneer", "ghee", "butter", "cheese", "milk", "cream",
        "curd", "yogurt", "egg", "honey", "dairy", "mayonnaise"
    ],
    "jain": [
        "chicken", "beef", "pork", "mutton", "fish", "prawn", "seafood", "egg",
        "onion", "garlic", "potato", "carrot", "radish", "beetroot", "ginger"
    ],
    "halal": [
        "pork", "bacon", "ham", "lard", "pork belly", "wine", "beer", "rum", "alcohol"
    ]
}


# Modifiers, regional styles, city names, and noise words stripped during dish normalization
DISH_MODIFIERS = {
    "the", "a", "an", "with", "and", "in", "of", "for", "at", "by", "on", "to",
    "style", "authentic", "classic", "traditional", "famous", "special", "best",
    "homemade", "hot", "fresh", "steamed", "fried", "deep-fried", "crispy", "roasted",
    "baked", "grilled", "boiled", "slow-cooked", "pan-fried", "stir-fried", "tandoori",
    "tawa", "puneri", "mumbai", "bombay", "delhi", "hyderabadi", "kolkata", "bengali",
    "rajasthani", "south indian", "north indian", "indian", "maharashtrian", "tokyo",
    "japanese", "thai", "italian", "french", "pure", "royal", "local", "regional",
    "signature", "deluxe", "plate", "bowl", "platter", "serving", "portion", "combo",
    "item", "artisanal", "pune", "jaipur", "hyderabad", "paris", "rome", "bangkok",
    "london", "singapore", "dubai", "amritsar", "goa", "chennai", "bengaluru",
    "ahmedabad", "dish", "specialty", "heritage", "kutchi", "kutch", "gujarati",
    "godhra", "panchmahal", "marwari", "central", "jain", "vegan", "halal", "kosher",
    "vegetarian", "non-vegetarian", "nonveg", "veg", "sattvic", "swaminarayan",
    "fasting", "upvas", "muscat", "omani", "oman", "arabic", "arabian", "khaleeji",
    "middle eastern", "gulf", "persian", "lebanese", "turkish", "asian", "american",
    "continental", "western", "oriental", "coastal", "malabari", "goan", "punjabi",
    "kashmiri", "chettinad", "lucknow", "awadhi", "bil", "zeit", "bi", "al", "el",
    "maa", "white", "red", "green", "black", "yellow", "dry"
}

# Generic accompaniment and preparation tokens that should NOT alone trigger false positive duplicate matches
ACCOMPANIMENT_WORDS = {
    "pav", "pao", "roti", "naan", "rice", "bhat", "bhaat", "bread", "bun",
    "puri", "poori", "toast", "curry", "fry", "masala", "bhaji", "vadi",
    "khichdi", "usal", "sabzi", "saag", "gravy", "soup", "stew", "roast",
    "snack", "plate", "platter", "bowl", "roll", "chaat", "salad",
    "ramen", "soba", "udon", "sushi", "noodles", "pasta",
    "breakfast", "lunch", "dinner"
}

# Generic protein, vegetable, and ingredient tokens that should NOT alone trigger false duplicate matches
GENERIC_INGREDIENT_WORDS = {
    "chicken", "mutton", "lamb", "beef", "pork", "fish", "prawn", "crab",
    "egg", "paneer", "tofu", "aloo", "potato", "gobi", "palak", "methi",
    "veg", "vegetable", "mixed", "special", "hot", "sweet", "dry", "fried",
    "curry", "gravy", "masala", "spicy", "plain", "butter", "cheese",
    "dal", "daal", "dhal", "lentil", "lentils", "chana", "moong", "urad",
    "masoor", "toor", "matar", "peas", "corn", "capsicum", "mushroom", "soya",
    "kaju", "badam", "pista", "cashew", "almond", "coconut", "lemon", "mango",
    "banana", "apple", "fruit", "dryfruit", "rose", "gulkand", "kesar",
    "saffron", "elaichi", "cardamom", "jeera", "cumin", "pepper", "sesame",
    "til", "jaggery", "gur", "sugar", "besan", "gram", "flour", "atta", "maida",
    "suji", "sooji", "rava", "curd", "dahi", "milk", "cream", "malai", "sev",
    "khakhra", "papad", "chutney", "pickle"
}

# Core culinary roots whose presence in both dishes indicates the same core food concept
CORE_DISH_ROOTS = {
    "misal", "modak", "poha", "pohe", "pav bhaji", "puran poli",
    "thalipeeth", "pithla", "biryani", "pulao",
    "dosa", "idli", "uttapam", "paratha", "kulcha", "bhature", "chole",
    "tempura", "yakitori", "tonkatsu",
    "pad thai", "khao soi", "tom yum", "pizza", "burger", "risotto",
    "taco", "burrito", "croissant", "crepe", "fondue", "raclette", "kachori",
    "samosa", "jalebi", "gulab jamun", "halwa", "rasgulla", "kathi roll",
    "haleem", "nihari", "sheera", "shrikhand", "basundi", "amti", "solkadhi",
    "dal makhani", "butter chicken", "mastani", "thali", "shuwa", "harees", "madrouba",
    "luqaimat", "mishkak", "kahwa"
}

# Explicit culinary-safe canonical food aliases (Bug 4 & Bug 6)
# Maps variants and regional names directly to their canonical food identity
CANONICAL_FOOD_ALIASES: Dict[str, str] = {
    # Misal variants
    "puneri misal": "misal pav",
    "kat misal": "misal pav",
    "kolhapuri misal": "misal pav",
    "misal": "misal pav",
    "misal pao": "misal pav",
    "puneri misal pav": "misal pav",

    # Poha variants
    "kanda poha": "kanda poha",
    "pohe": "kanda poha",
    "kanda pohe": "kanda poha",
    "dadpe pohe": "kanda poha",
    "poha": "kanda poha",
    "batata poha": "kanda poha",

    # Vada variants
    "batata vada": "vada pav",
    "wada pav": "vada pav",
    "batata wada": "vada pav",
    "vada pao": "vada pav",
    "pohe vada": "vada pav",

    # Pav Bhaji variants
    "pav bhaji": "pav bhaji",
    "pao bhaji": "pav bhaji",
    "cheese pav bhaji": "pav bhaji",
    "masala pav": "pav bhaji",

    # Modak / Sweets
    "ukadiche modak": "ukadiche modak",
    "modak": "ukadiche modak",
    "puran poli": "puran poli",
    "poli": "puran poli",

    # Thali
    "maharashtrian thali": "maharashtrian thali",
    "pune thali": "maharashtrian thali",
    "veg thali": "maharashtrian thali",

    # Mutton / Non-veg
    "pune style mutton with bhakri": "mutton bhakri",
    "mutton bhakri": "mutton bhakri",
    "sukka mutton": "mutton bhakri",

    # Delhi staples
    "chole bhature": "chole bhature",
    "chhole bhature": "chole bhature",
    "chole bhatura": "chole bhature",

    # Chaat
    "pani puri": "pani puri",
    "golgappa": "pani puri",
    "golgappe": "pani puri",
    "phuchka": "pani puri",
    "bhel": "bhel puri",
    "bhel puri": "bhel puri",

    # Japanese
    "tonkotsu ramen": "tonkotsu ramen",
    "shoyu ramen": "shoyu ramen",
    "miso ramen": "miso ramen",
    "edomae sushi": "edomae sushi",
    "nigiri sushi": "edomae sushi",
    "sushi": "edomae sushi",

    # Thai
    "pad thai": "pad thai",
    "som tum": "som tum papaya salad",
    "som tum papaya salad": "som tum papaya salad",
    "tom yum": "tom yum goong",
    "tom yum goong": "tom yum goong",
    "mango sticky rice": "mango sticky rice",

    # French
    "croissant": "butter croissant",
    "butter croissant": "butter croissant",
    "pain au chocolat": "pain au chocolat",

    # Italian
    "spaghetti carbonara": "spaghetti carbonara",
    "carbonara": "spaghetti carbonara",
    "cacio e pepe": "cacio e pepe",
    "pizza margherita": "pizza margherita",
    "margherita pizza": "pizza margherita",
}

from difflib import SequenceMatcher


def normalize_dish_name(dish: str) -> str:
    """Normalize dish name for robust deduplication and comparison."""
    cleaned = (dish or "").lower().strip()
    cleaned = re.sub(r"\(.*?\)", "", cleaned).strip()
    cleaned = re.sub(r"[^a-z0-9\s]", "", cleaned)
    tokens = [t for t in cleaned.split() if t not in DISH_MODIFIERS]
    return " ".join(tokens)


def are_dishes_duplicate(dish1: str, dish2: str) -> bool:
    """
    Check if two dish names refer to the exact same or root-variant dish.
    Detects:
    1. Exact normalized match.
    2. Explicit canonical alias collision (e.g. 'Puneri Misal' vs 'Misal Pav').
    3. Close spelling/phonetic sequence similarity (e.g. 'Vada Pav' vs 'Vada Pao').
    4. Shared core culinary roots using word boundaries (e.g. 'Modak' in 'Ukadiche Modak').
    5. Shared key tokens, strictly excluding accompaniments and generic ingredients
       to prevent false positives (e.g. 'Thalipeeth' vs 'Maharashtrian Thali',
       'Misal Pav' vs 'Pav Bhaji', 'Kothimbir Vadi' vs 'Alu Vadi').
    """
    n1 = normalize_dish_name(dish1)
    n2 = normalize_dish_name(dish2)
    if not n1 or not n2:
        return False
    if n1 == n2:
        return True

    # Check explicit canonical alias mapping
    canon1 = CANONICAL_FOOD_ALIASES.get(n1) or CANONICAL_FOOD_ALIASES.get(dish1.strip().lower())
    canon2 = CANONICAL_FOOD_ALIASES.get(n2) or CANONICAL_FOOD_ALIASES.get(dish2.strip().lower())
    if canon1 and canon2 and canon1 == canon2:
        return True

    # Sequence similarity for close phonetic and spelling variants (e.g. Vada Pav vs Vada Pao)
    if SequenceMatcher(None, n1, n2).ratio() >= 0.82:
        return True

    # Check shared core dish roots with strict word boundaries
    d1_text = f" {n1} {dish1.lower()} "
    d2_text = f" {n2} {dish2.lower()} "
    for root in CORE_DISH_ROOTS:
        pattern = rf"\b{re.escape(root)}\b"
        if re.search(pattern, d1_text) and re.search(pattern, d2_text):
            return True

    # Cross-match common spelling variants
    if re.search(r"\b(poha|pohe)\b", d1_text) and re.search(r"\b(poha|pohe)\b", d2_text):
        return True

    t1 = set(n1.split())
    t2 = set(n2.split())
    # Subtract both accompaniment words, generic protein/ingredient terms, and modifiers
    sig1 = t1 - ACCOMPANIMENT_WORDS - GENERIC_INGREDIENT_WORDS - DISH_MODIFIERS
    sig2 = t2 - ACCOMPANIMENT_WORDS - GENERIC_INGREDIENT_WORDS - DISH_MODIFIERS

    if not sig1 or not sig2:
        t1_remain = t1 - DISH_MODIFIERS
        t2_remain = t2 - DISH_MODIFIERS
        if t1_remain == t2_remain and t1_remain:
            return True
        return False

    if sig1 == sig2:
        return True

    # Subset match: only if at least one side is a single core concept (e.g. 'dhokla' in 'khaman dhokla')
    if (len(sig1) == 1 and sig1.issubset(sig2)) or (len(sig2) == 1 and sig2.issubset(sig1)):
        return True

    if len(sig1 & sig2) >= 2:
        return True

    return False


def infer_food_category(dish: str, cuisine: str, description: str, meal_type: str) -> str:
    """Classify a meal into a representative culinary category for diversity tracking."""
    text = f"{dish} {cuisine} {description}".lower()
    for cat_name, keywords in CATEGORY_PATTERNS:
        for kw in keywords:
            if kw in text:
                return cat_name

    m_lower = (meal_type or "").lower()
    if "breakfast" in m_lower:
        return "breakfast_staple"
    if "evening" in m_lower or "snack" in m_lower:
        return "snack_light_bite"
    return "regional_specialty"


def check_dietary_compliance(meal: Meal, diet: str) -> Tuple[bool, Optional[str]]:
    """Verify that a meal strictly adheres to the requested dietary restriction."""
    d_clean = (diet or "").strip().lower()
    violation_words = DIET_VIOLATIONS.get(d_clean)
    if not violation_words:
        return True, None

    text = f"{meal.dish} {meal.description} {meal.cuisine}".lower()

    # Strip explicit negation contexts (e.g. 'without onion or garlic', 'no garlic', 'free from dairy', etc.)
    cleaned_text = re.sub(
        r"\b(?:without|no|free from|free of|zero|exclude|excluding|strictly without|omits?|omitting)\s+[a-z0-9\s,]+?(?=[.;\n]|$)",
        " ",
        text,
        flags=re.IGNORECASE,
    )

    for bad_word in violation_words:
        pattern = rf"\b{re.escape(bad_word)}\b"
        if re.search(pattern, cleaned_text):
            return False, f"Contains forbidden ingredient '{bad_word}' for {diet} diet."

    return True, None


class DiversityTracker:
    """
    Stateful tracker that monitors dish, cuisine, and category variety across batches.
    Provides compact context to prompt subsequent batches without token bloat.
    """
    def __init__(self, destination: str, diet: str, total_days: int):
        self.destination = destination
        self.diet = diet
        self.total_days = total_days
        self.used_dishes_normalized: Set[str] = set()
        self.used_dishes_raw: List[str] = []
        self.used_cuisines: List[str] = []
        self.used_categories: Set[str] = set()
        self.total_meals_planned: int = 0

    def add_meal(self, meal: Meal, day_num: int):
        if not meal or not meal.dish:
            return
        norm_name = normalize_dish_name(meal.dish)
        self.used_dishes_normalized.add(norm_name)
        self.used_dishes_raw.append(meal.dish)
        if meal.cuisine:
            c_clean = meal.cuisine.strip()
            if c_clean and c_clean not in self.used_cuisines:
                self.used_cuisines.append(c_clean)

        cat = infer_food_category(meal.dish, meal.cuisine, meal.description, meal.meal_type)
        self.used_categories.add(cat)
        self.total_meals_planned += 1

    def add_day(self, day_itinerary: DayItinerary):
        for meal in [day_itinerary.breakfast, day_itinerary.lunch, day_itinerary.evening, day_itinerary.dinner]:
            if meal:
                self.add_meal(meal, day_itinerary.day)

    def is_dish_used(self, dish_name: str) -> bool:
        norm = normalize_dish_name(dish_name)
        if norm in self.used_dishes_normalized:
            return True
        for used in self.used_dishes_normalized:
            if are_dishes_duplicate(dish_name, used):
                return True
        return False

    def build_diversity_prompt_context(self, next_start_day: int, next_end_day: int) -> str:
        """
        Produce a compact, high-impact prompt segment detailing already planned items
        and instructing the model on which culinary categories to explore next.
        """
        if not self.used_dishes_raw:
            return ""

        recent_dishes = list(dict.fromkeys(self.used_dishes_raw))[-12:]
        dishes_str = ", ".join(f"'{d}'" for d in recent_dishes)
        cats_str = ", ".join(sorted(list(self.used_categories)))

        prompt_segment = (
            f"\n\n--- DIVERSITY CONTEXT (TRIP PROGRESSION) ---\n"
            f"Already planned dishes on this trip ({len(self.used_dishes_raw)} meals so far):\n"
            f"[{dishes_str}]\n"
            f"Already explored food categories: [{cats_str}].\n"
            f"CRITICAL INSTRUCTIONS FOR DAYS {next_start_day} TO {next_end_day}:\n"
            f"1. DO NOT repeat ANY dish listed above. Introduce fresh, authentic {self.destination} food specialties.\n"
            f"2. Broaden variety: explore different cooking styles (e.g. street stall, tawa, clay oven, tandoor, fermented, slow-simmered, wok, market bite).\n"
            f"3. Keep the authentic local culinary identity of {self.destination} central."
        )
        return prompt_segment

    def get_diversity_metrics(self) -> Dict[str, Any]:
        """Compute objective diversity metrics for logging, tests, and reporting."""
        total = len(self.used_dishes_raw)
        unique_dishes = len(self.used_dishes_normalized)
        repeated = total - unique_dishes
        return {
            "total_meals": total,
            "unique_dishes": unique_dishes,
            "repeated_dishes": repeated,
            "unique_cuisines_count": len(self.used_cuisines),
            "unique_cuisines": list(self.used_cuisines),
            "unique_categories_count": len(self.used_categories),
            "unique_categories": sorted(list(self.used_categories)),
            "diversity_ratio": round(unique_dishes / total, 3) if total > 0 else 1.0,
        }


def validate_batch_diversity(
    batch_days: List[DayItinerary],
    tracker: DiversityTracker,
    destination: str,
    diet: str,
) -> Tuple[bool, List[str]]:
    """
    Deterministically validate a newly generated batch before accepting it.
    Returns (is_valid, list_of_violations).
    """
    violations: List[str] = []
    seen_in_batch: Set[str] = set()

    for day in batch_days:
        for m_key, meal in [
            ("breakfast", day.breakfast),
            ("lunch", day.lunch),
            ("evening", day.evening),
            ("dinner", day.dinner),
        ]:
            if not meal or not meal.dish:
                violations.append(f"Day {day.day} {m_key} is missing or has an empty dish name.")
                continue

            # 1. Check for duplicate within current batch
            if any(are_dishes_duplicate(meal.dish, seen) for seen in seen_in_batch):
                violations.append(f"Day {day.day} {m_key} repeats dish '{meal.dish}' within the same batch.")
            seen_in_batch.add(meal.dish)

            # 2. Check for duplicate against previously planned days
            if tracker.is_dish_used(meal.dish):
                violations.append(f"Day {day.day} {m_key} dish '{meal.dish}' was already used in a previous day.")

            # 3. Check dietary compliance
            compliant, diet_err = check_dietary_compliance(meal, diet)
            if not compliant and diet_err:
                violations.append(f"Day {day.day} {m_key} ('{meal.dish}') dietary violation: {diet_err}")

            # 4. Check for excessive generic international food
            dish_lower = meal.dish.lower()
            for gen_food in GENERIC_GLOBAL_FOODS:
                if gen_food in dish_lower and destination.lower() not in ("new york", "chicago", "naples", "rome"):
                    violations.append(f"Day {day.day} {m_key} uses generic international food '{meal.dish}' in authentic destination '{destination}'.")

    return len(violations) == 0, violations
