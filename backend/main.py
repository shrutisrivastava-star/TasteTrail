import logging
import os
import time
from pathlib import Path
from dotenv import load_dotenv
from typing import Optional
from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from groq import Groq

from models import ItineraryRequest, ItineraryResponse, RestaurantSearchResponse
from groq_service import (
    generate_food_itinerary,
    GroqAuthException,
    GroqRateLimitException,
    GroqServiceException,
)
from geoapify_service import (
    enrich_itinerary_with_restaurants,
    search_restaurants,
    GeoapifyAuthException,
    GeoapifyQuotaException,
    GeoapifyServiceException,
)
from city_food_service import discover_city_food_profile
from food_discovery_service import (
    discover_places,
    assign_restaurants,
    validate_final_itinerary,
    enrich_itinerary_with_food_places,
)

logger = logging.getLogger("tastetrail")

# Load environment variables from .env located in the backend directory
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

app = FastAPI(title="TasteTrail API", version="3.1.0")

# Configure CORS for local development with React frontend
origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def read_root():
    return {"message": "TasteTrail API"}


@app.get("/health")
def read_health():
    return {"status": "ok"}


@app.get("/api/test-ai")
def test_ai():
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key or api_key == "PASTE_MY_GROQ_KEY_HERE":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="GROQ_API_KEY is not configured in backend/.env. Please set a valid key.",
        )

    preferred_model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    candidate_models = list(
        dict.fromkeys([
            preferred_model,
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "qwen/qwen3.8-27b",
        ])
    )

    client = Groq(api_key=api_key)
    last_error = None

    for model_name in candidate_models:
        try:
            chat_completion = client.chat.completions.create(
                messages=[
                    {
                        "role": "user",
                        "content": "Reply with exactly: Groq connection successful.",
                    }
                ],
                model=model_name,
                temperature=0.0,
                max_tokens=200,
            )
            raw_content = chat_completion.choices[0].message.content or ""
            message_content = raw_content.strip()
            if not message_content:
                message_content = "Groq connection successful."

            return {
                "status": "success",
                "message": message_content,
            }
        except Exception as e:
            last_error = e
            err_str = str(e)
            if "model_not_found" in err_str or "404" in err_str:
                continue
            break

    error_detail = str(last_error) if last_error else "Unknown error"
    if api_key and api_key in error_detail:
        error_detail = error_detail.replace(api_key, "[REDACTED]")

    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"Groq API request failed: {error_detail}",
    )


@app.post(
    "/api/generate-itinerary",
    response_model=ItineraryResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate AI-powered food itinerary",
)
def generate_itinerary(request: ItineraryRequest):
    """
    Generate a personalized, day-by-day authentic food travel itinerary
    using Groq AI, strictly adhering to dietary preferences and day count.
    Supports 1 to 14 days with intelligent batching and safe token limits.
    """
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or api_key == "PASTE_MY_GROQ_KEY_HERE":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server configuration error: GROQ_API_KEY is not configured in backend/.env.",
        )

    t_total0 = time.time()
    try:
        # Step 1: Discover City Food Profile (Primary Step - In-Memory Cached)
        t_cf0 = time.time()
        profile = discover_city_food_profile(
            city=request.destination,
            diet=request.diet,
            groq_api_key=api_key,
        )
        city_food_ms = int((time.time() - t_cf0) * 1000)

        # Step 2: Fast AI Itinerary Planning & Deterministic Zero-Repeat Assembly
        t_groq0 = time.time()
        itinerary = generate_food_itinerary(
            request=request,
            api_key=api_key,
            food_pool=profile,
        )
        groq_ms = int((time.time() - t_groq0) * 1000)

        # Step 3: Optional Real Food-Place Enrichment (Secondary - Non-blocking Geoapify)
        geoapify_key = os.getenv("GEOAPIFY_API_KEY")
        t_enrich0 = time.time()
        itinerary = enrich_itinerary_with_food_places(
            itinerary=itinerary,
            api_key=geoapify_key,
            profile=profile,
        )
        enrich_ms = int((time.time() - t_enrich0) * 1000)
        total_ms = int((time.time() - t_total0) * 1000)

        itinerary.city_food_ms = city_food_ms
        itinerary.groq_ms = groq_ms
        itinerary.enrich_ms = enrich_ms
        itinerary.total_ms = total_ms

        logger.info(
            f"Itinerary pipeline complete for '{request.destination}' ({request.days}d): "
            f"city_food_ms={city_food_ms}, groq_ms={groq_ms}, enrich_ms={enrich_ms}, total_ms={total_ms}."
        )

        return itinerary
    except ValueError as ve:
        # Client validation or parsing error
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid itinerary request: {str(ve)}",
        )
    except GroqRateLimitException as rle:
        logger.warning(f"Groq rate/token limit: {rle}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="AI generation is temporarily busy or rate-limited. Please try again in a few moments.",
        )
    except GroqAuthException as gae:
        logger.error(f"Groq auth error: {gae}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="AI service configuration error: Invalid or unauthorized API key.",
        )
    except GroqServiceException as gse:
        logger.error(f"Groq service error: {gse}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI generation is temporarily unavailable. Please try again.",
        )
    except Exception as e:
        logger.error(f"Unexpected server error: {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while curating the food journey. Please try again.",
        )


@app.get(
    "/api/test-restaurants",
    response_model=RestaurantSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Search real restaurants via Geoapify Places API (Phase 4B)",
)
def test_restaurants(
    destination: str = Query(..., min_length=1, max_length=100, description="Destination city, area, or region"),
    query: Optional[str] = Query(None, max_length=100, description="Optional restaurant name or cuisine query"),
    limit: int = Query(10, ge=1, le=50, description="Maximum number of restaurants to return (1-50)"),
):
    """
    Search for real restaurants in a destination using Geoapify Places API.
    Returns clean, structured restaurant data including name, address, coordinates,
    categories, cuisine, and contact/opening hours if available from the provider.
    """
    api_key = os.getenv("GEOAPIFY_API_KEY")
    if not api_key or api_key.strip() in ("", "PASTE_MY_GEOAPIFY_KEY_HERE"):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server configuration error: GEOAPIFY_API_KEY is not configured in backend/.env.",
        )

    try:
        results = search_restaurants(
            destination=destination,
            query=query,
            limit=limit,
            api_key=api_key,
        )
        return results
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve),
        )
    except GeoapifyAuthException as gae:
        logger.error(f"Geoapify auth error: {gae}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Places service configuration error: Invalid or unauthorized API key.",
        )
    except GeoapifyQuotaException as gqe:
        logger.warning(f"Geoapify rate/quota limit: {gqe}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Places service is temporarily busy or rate-limited. Please try again in a few moments.",
        )
    except GeoapifyServiceException as gse:
        logger.error(f"Geoapify service error: {gse}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Places search service is temporarily unavailable. Please try again.",
        )
    except Exception as e:
        logger.error(f"Unexpected error in test-restaurants: {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while searching for restaurants.",
        )

