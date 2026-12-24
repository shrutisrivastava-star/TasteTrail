from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class ItineraryRequest(BaseModel):
    destination: str = Field(..., min_length=1, max_length=100, description="City, region, or travel destination")
    days: int = Field(..., ge=1, le=14, description="Trip duration in days (1-14)")
    diet: str = Field(..., min_length=1, max_length=50, description="Dietary preference")

    @field_validator("destination", "diet")
    @classmethod
    def validate_not_empty_or_whitespace(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Field cannot be empty or whitespace only")
        return trimmed


class RestaurantCoordinates(BaseModel):
    lat: float = Field(..., description="Latitude coordinate")
    lon: float = Field(..., description="Longitude coordinate")


class Restaurant(BaseModel):
    id: str = Field(..., description="Unique place identifier")
    name: str = Field(..., description="Name of the restaurant")
    address: str = Field(..., description="Full formatted address")
    address_line1: Optional[str] = Field(None, description="Primary address line / street")
    address_line2: Optional[str] = Field(None, description="Secondary address line / city")
    city: Optional[str] = Field(None, description="City or municipality")
    country: Optional[str] = Field(None, description="Country")
    coordinates: RestaurantCoordinates = Field(..., description="Geographic coordinates")
    categories: List[str] = Field(default_factory=list, description="Place categories")
    cuisine: Optional[str] = Field(None, description="Cuisine type if available")
    opening_hours: Optional[str] = Field(None, description="Operating hours if available")
    website: Optional[str] = Field(None, description="Official website URL if available")
    phone: Optional[str] = Field(None, description="Contact phone number if available")
    distance_meters: Optional[float] = Field(None, description="Distance from search center in meters")
    source: str = Field(default="geoapify", description="Data provider source")


class FoodExperience(BaseModel):
    id: str = Field(..., description="Unique experience identifier")
    name: str = Field(..., description="Name of the food place or experience")
    type: str = Field(
        ...,
        description="Experience type: restaurant, premium_restaurant, local_restaurant, specialty_restaurant, cafe, bakery, sweet_shop, specialty_food_shop, street_stall, hawker, food_cart, food_market, food_street, food_area, culinary_district, heritage_food_establishment, local_eatery"
    )
    subtype: Optional[str] = Field(None, description="Granular subtype, e.g. 'Misal Specialist', 'Irani Cafe', 'Heritage Mithai Mart'")
    address: str = Field(..., description="Full address or area location")
    address_line1: Optional[str] = Field(None, description="Primary address line / street")
    address_line2: Optional[str] = Field(None, description="Secondary address line / city")
    city: Optional[str] = Field(None, description="City or municipality")
    country: Optional[str] = Field(None, description="Country")
    coordinates: RestaurantCoordinates = Field(..., description="Geographic coordinates")
    latitude: Optional[float] = Field(None, description="Direct latitude coordinate")
    longitude: Optional[float] = Field(None, description="Direct longitude coordinate")
    cuisine: Optional[str] = Field(None, description="Cuisine type if available")
    food_categories: List[str] = Field(default_factory=list, description="Place categories")
    rating: Optional[float] = Field(None, description="User rating if available")
    review_count: Optional[int] = Field(None, description="Review count if available")
    price_level: Optional[str] = Field(None, description="Price level indicator")
    opening_hours: Optional[str] = Field(None, description="Operating hours if available")
    website: Optional[str] = Field(None, description="Official website URL if available")
    phone: Optional[str] = Field(None, description="Contact phone number if available")
    distance_meters: Optional[float] = Field(None, description="Distance from destination center in meters")
    source: str = Field(default="geoapify", description="Data provider source")
    relevance_score: float = Field(default=0.0, description="Overall matching relevance score")
    food_match_score: float = Field(default=0.0, description="Food-specific relevance score")
    local_relevance_score: float = Field(default=0.0, description="Local destination relevance score")
    experience_score: float = Field(default=0.0, description="Experience quality/authenticity score")
    evidence_level: str = Field(
        default="EXACT_DISH",
        description="Standardized evidence level: EXACT_DISH, CUISINE_MATCH, FOOD_CATEGORY_MATCH, FOOD_AREA, GENERAL_FOOD_PLACE"
    )
    search_intent: Optional[str] = Field(None, description="The culinary search intent used to identify this place")
    is_dish_match: bool = Field(default=False, description="True only if verified dish-specific evidence exists")
    why_experience_here: Optional[str] = Field(None, description="Truthful explanation of why this experience was matched")
    venue_match: bool = Field(default=False, description="True if venue is matched (exact or cuisine match), False for food area or none")
    venue_confidence: float = Field(default=0.0, description="Internal venue confidence score (0.0 to 1.0)")
    venue_match_reason: Optional[str] = Field(None, description="Truthful explanation of venue match justification")
    fallback_type: str = Field(
        default="none",
        description="Fallback type: exact_dish_match, cuisine_match, food_area, none"
    )

    def to_restaurant(self) -> Restaurant:
        """Helper to mirror as a legacy Restaurant for backwards compatibility."""
        return Restaurant(
            id=self.id,
            name=self.name,
            address=self.address,
            address_line1=self.address_line1,
            address_line2=self.address_line2,
            city=self.city,
            country=self.country,
            coordinates=self.coordinates,
            categories=self.food_categories,
            cuisine=self.cuisine,
            opening_hours=self.opening_hours,
            website=self.website,
            phone=self.phone,
            distance_meters=self.distance_meters,
            source=self.source,
        )


class Meal(BaseModel):
    meal_type: str = Field(..., description="Type of meal (e.g. Breakfast, Lunch, Evening Snack, Dinner)")
    dish: str = Field(..., description="Name of the authentic local dish")
    cuisine: str = Field(..., description="Cuisine type or regional culinary style")
    origin_cuisine: Optional[str] = Field(None, description="Historical or cultural origin cuisine of the dish")
    local_relevance: Optional[str] = Field(None, description="Cultural relevance of the dish to this destination")
    description: str = Field(..., description="Sensory and cultural description of the dish")
    why_try: str = Field(..., description="Why this dish is an essential culinary experience")
    approximate_price: str = Field(..., description="Estimated price range or affordability indicator")
    recommended_time: str = Field(..., description="Optimal time of day to enjoy this meal")
    food_experience: Optional[FoodExperience] = Field(None, description="Real food experience recommendation")
    restaurant: Optional[Restaurant] = Field(None, description="Real verified restaurant recommendation (legacy alias)")
    venue_match: bool = Field(default=False, description="True if venue is matched (exact or cuisine match), False for food area or none")
    venue_confidence: float = Field(default=0.0, description="Internal venue confidence score (0.0 to 1.0)")
    venue_match_reason: Optional[str] = Field(None, description="Truthful explanation of venue match justification")
    fallback_type: str = Field(
        default="none",
        description="Fallback type: exact_dish_match, cuisine_match, food_area, none"
    )


class DayItinerary(BaseModel):
    day: int = Field(..., ge=1, le=14, description="Day number of the itinerary")
    breakfast: Meal
    lunch: Meal
    evening: Meal
    dinner: Meal


class ItineraryResponse(BaseModel):
    destination: str
    days: int
    diet: str
    itinerary: List[DayItinerary]
    city_food_ms: Optional[int] = None
    groq_ms: Optional[int] = None
    enrich_ms: Optional[int] = None
    total_ms: Optional[int] = None
    quality_control_metrics: Optional[dict] = None


class RestaurantSearchResponse(BaseModel):
    destination: str = Field(..., description="Searched destination")
    query: Optional[str] = Field(None, description="Optional search term or filter")
    total: int = Field(..., description="Total number of restaurants returned")
    restaurants: List[Restaurant] = Field(default_factory=list, description="List of restaurants")

