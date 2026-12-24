# TasteTrail

TasteTrail is an AI-powered food and travel planner that generates personalized, day-by-day culinary itineraries tailored to a traveler's destination, trip duration (1–14 days), and dietary preference. It combines fast LLM-based culinary planning (via Groq) with real-world food-place discovery (via Geoapify), evidence-based dish-to-venue matching, and post-generation quality control.

---

## Problem Statement & Objective

Traditional travel planners treat food as an afterthought—often attaching the nearest generic restaurant to a dish regardless of whether that venue actually serves it, repeating dishes across longer trips, or fabricating claims about venues.

**TasteTrail's objective** is to separate *what food to try* from *where to experience it*, delivering:
- Authentic, destination-specific meals for Breakfast, Lunch, Evening Snack, and Dinner.
- Strict dietary compliance (`No preference`, `Vegetarian`, `Non-vegetarian`, `Vegan`, `Jain`, `Halal`).
- Real-world food experiences (not just conventional restaurants—also cafes, bakeries, sweet shops, street stalls, hawkers, food markets, food streets, and culinary districts).
- Honest evidence attribution: a nearby POI is never presented as proof that it serves a specific dish unless matching evidence exists, and unsupported marketing claims are scrubbed.

---

## Key Features

- **Personalized Multi-Day Itineraries (1–14 Days)**: Generates structured 4-meal daily itineraries (Breakfast, Lunch, Evening Snack, Dinner) with dish descriptions, cultural relevance, origin cuisine, price estimates, and recommended timing.
- **City Food Profile Discovery (`city_food_service.py`)**: Uses curated culinary knowledge for prominent cities (including Mumbai, Pune, Bangkok, Tokyo, Kutch, Jaipur, Godhra, Paris, and Muscat) plus dynamic AI discovery via Groq for other destinations, cached in memory for 60 minutes per `(city, diet)`.
- **Fast Compact AI Planning (`groq_service.py`)**: Plans trip itineraries by selecting exclusively from authenticated candidate IDs (preventing invented dishes and synthetic placeholders) with fallback model support.
- **Food-First Experience Discovery & Matching (`food_discovery_service.py`, `geoapify_service.py`)**:
  - Batched Geoapify Places discovery across restaurants, cafes, bakeries, confectionery, fast food, food courts, and marketplaces.
  - Supports 17+ experience types (e.g., `street_stall`, `hawker`, `sweet_shop`, `bakery`, `cafe`, `food_market`, `food_street`, `culinary_district`, `heritage_food_establishment`, `premium_restaurant`, `local_eatery`).
  - Negative guardrails prevent mismatched pairings (e.g., non-food POIs, foreign fast-food chains for regional dishes, sweet shops for meat dishes, tea cafes for heavy curries).
  - Weighted scoring prioritizes dish relevance over cuisine, category, destination relevance, and distance.
  - Deterministic fallback ladder down to grounded destination food areas when no individual venue passes relevance gates.
- **Food Evidence & Quality Control (`quality_control_service.py`, `diversity_service.py`)**:
  - Tracks `venue_match`, `venue_confidence`, `venue_match_reason`, and `fallback_type` (`exact_dish_match`, `cuisine_match`, `food_area`, `none`) on enriched meals and experiences.
  - Enforces trip-level dish uniqueness, venue uniqueness, food-area frequency caps, consecutive-day area diversity, daily cuisine variety, and negation-aware dietary compliance.
  - Scrubs unsupported claims (such as *"specializes in"*, *"world-famous"*, *"pioneered"*, or unverified founding years).
- **Interactive React UI**: Modern editorial dark-theme interface with destination showcase cards, trip configuration modal, animated loading journey, day-by-day itinerary viewer, dynamic experience-type badges, and live backend health status indicator.

---

## Technology Stack

### Frontend
- **Framework**: React 19
- **Build Tool**: Vite 8
- **Styling**: Tailwind CSS 4 (`@tailwindcss/vite`)
- **Animations**: Framer Motion
- **Icons**: Lucide React
- **Linting**: Oxlint

### Backend
- **Language**: Python 3.10+ (developed on Python 3.14)
- **Framework**: FastAPI
- **ASGI Server**: Uvicorn
- **Validation**: Pydantic v2
- **AI Provider**: Groq SDK (`groq`)
- **Places Provider**: Geoapify Places API (via `httpx`)
- **Configuration**: `python-dotenv`
- **CORS**: Configured for `http://localhost:5173` and `http://127.0.0.1:5173`

---

## System Architecture & Workflow

```text
User Input (destination, days, diet)
        │
        ▼
┌───────────────────────────────────────────┐
│  React + Vite Frontend (localhost:5173)   │
└───────────────────┬───────────────────────┘
                    │ POST /api/generate-itinerary
                    ▼
┌───────────────────────────────────────────┐
│  FastAPI Backend (localhost:8000)         │
│                                           │
│  1. City Food Profile Discovery           │
│     (city_food_service.py, 60-min cache)  │
│  2. Fast AI Planning & Assembly           │
│     (groq_service.py + diversity rules)   │
│  3. Real Food-Place Enrichment            │
│     (food_discovery_service.py + Geoapify)│
│  4. Evidence & Quality Control Pass       │
│     (quality_control_service.py)          │
└───────────────────┬───────────────────────┘
                    │ ItineraryResponse + timing & QC metrics
                    ▼
       Interactive Itinerary & Experience Cards
```

---

## Project Structure

```text
TasteTrail/
├── backend/
│   ├── main.py                     # FastAPI app, CORS, and API endpoints
│   ├── models.py                   # Pydantic schemas (FoodExperience, Meal, ItineraryResponse, etc.)
│   ├── city_food_service.py        # Curated seeds, dynamic AI city food discovery, caching & assembly
│   ├── groq_service.py             # Compact Groq itinerary planning engine with fallback models
│   ├── diversity_service.py        # Dish deduplication, dietary compliance & diversity tracking
│   ├── food_discovery_service.py   # Food-first search intent, guardrails, scoring & area fallbacks
│   ├── geoapify_service.py         # Geoapify geocoding & places search integration
│   ├── quality_control_service.py  # Post-generation QC, repair passes & claim scrubbing
│   ├── requirements.txt            # Backend Python dependencies
│   ├── .env.example                # Environment variable template
│   └── test_*.py                   # Accuracy and quality-control test scripts
├── frontend/
│   ├── public/                     # Static assets (favicon, icons)
│   ├── src/
│   │   ├── components/             # UI components (Hero, TripConfigModal, ItineraryView, RestaurantCard, etc.)
│   │   ├── App.jsx                 # Main application state and API integration
│   │   ├── index.css               # Tailwind CSS entry
│   │   └── main.jsx                # React root entry
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── .gitignore
└── README.md
```

---

## Environment Variables

Copy `backend/.env.example` to `backend/.env` and provide your own API keys:

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `GROQ_API_KEY` | Yes | — | Groq API key for AI food discovery and itinerary planning. |
| `GEOAPIFY_API_KEY` | Optional | — | Geoapify API key for real-world place discovery and `/api/test-restaurants`. Without it, itineraries still generate using destination food areas. |
| `GROQ_MODEL` | Optional | `openai/gpt-oss-120b` (`llama-3.3-70b-versatile` in `/api/test-ai`) | Primary Groq model ID. |
| `GROQ_FALLBACK_MODELS` | Optional | `openai/gpt-oss-20b,qwen/qwen3.8-27b` | Comma-separated fallback Groq model IDs. |

> Never commit your `backend/.env` file. It is excluded by `.gitignore`.

---

## Installation & Running Locally

### Prerequisites
- Python 3.10+ (with `venv` and `pip`)
- Node.js 18+ and `npm`
- A [Groq API key](https://console.groq.com/keys)
- (Optional) A [Geoapify API key](https://myprojects.geoapify.com/)

### 1. Backend Setup

```bash
cd backend
```

Create and activate a virtual environment:
- **Windows (PowerShell)**:
  ```powershell
  python -m venv .venv
  .venv\Scripts\Activate.ps1
  ```
- **macOS / Linux**:
  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  ```

Install dependencies and configure environment variables:
```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your API keys:
- **Windows (PowerShell)**:
  ```powershell
  Copy-Item .env.example .env
  ```
- **macOS / Linux**:
  ```bash
  cp .env.example .env
  ```

Start the FastAPI server:
```bash
uvicorn main:app --reload --port 8000
```

The backend API will be available at:
- API base URL: `http://127.0.0.1:8000`
- Interactive Swagger docs: `http://127.0.0.1:8000/docs`

### 2. Frontend Setup

In a new terminal window:
```bash
cd frontend
npm install
npm run dev
```

The frontend will be available at `http://localhost:5173`.

---

## API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Root message (`{"message": "TasteTrail API"}`). |
| `GET` | `/health` | Health check endpoint (`{"status": "ok"}`). |
| `GET` | `/api/test-ai` | Verifies Groq API connectivity using configured model fallbacks. |
| `POST` | `/api/generate-itinerary` | Generates a personalized day-by-day food itinerary with real-world experience matching, timing breakdowns, and `quality_control_metrics`. |
| `GET` | `/api/test-restaurants` | Searches real restaurants via Geoapify (`?destination=...&query=...&limit=10`). |

### Example Request: `POST /api/generate-itinerary`

```json
{
  "destination": "Mumbai",
  "days": 3,
  "diet": "Vegetarian"
}
```

Supported `days`: `1` to `14`.  
Supported `diet` values include: `No preference`, `Vegetarian`, `Non-vegetarian`, `Vegan`, `Jain`, `Halal`.

The response returns `destination`, `days`, `diet`, `itinerary` (array of days containing `breakfast`, `lunch`, `evening`, and `dinner` meal objects with nested `food_experience` and legacy `restaurant` fields), pipeline timing fields (`city_food_ms`, `groq_ms`, `enrich_ms`, `total_ms`), and `quality_control_metrics`.

---

## Frontend Scripts

Run inside `frontend/`:
- `npm run dev` — Start Vite dev server
- `npm run build` — Build production bundle to `frontend/dist`
- `npm run lint` — Run Oxlint checks
- `npm run preview` — Preview production build locally
