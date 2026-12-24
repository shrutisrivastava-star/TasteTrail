"""
Pool diagnostic: inspect what discover_destination_food_places actually returns.
"""
import sys, os, io, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from dotenv import load_dotenv
from pathlib import Path
load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")

from food_discovery_service import discover_destination_food_places, _DISCOVERY_CACHE

# Clear cache to get fresh results
_DISCOVERY_CACHE.clear()

def inspect_pool(destination, diet):
    print(f"\n{'='*70}")
    print(f"POOL INSPECTION: {destination} ({diet})")
    print(f"{'='*70}")
    
    key = os.getenv("GEOAPIFY_API_KEY")
    pool = discover_destination_food_places(destination, diet, api_key=key, force_refresh=True)
    
    print(f"\nCenter: ({pool.center_lat:.4f}, {pool.center_lon:.4f})")
    print(f"Formatted address: {pool.formatted_address}")
    print(f"Discovery calls: {pool.discovery_call_count}")
    
    print(f"\nAvailable foods ({len(pool.available_foods)}):")
    for f in pool.available_foods:
        norm = f.lower().strip()
        cands = pool.food_candidates.get(norm, [])
        print(f"  {f} -> {len(cands)} candidates")
        for c in cands[:3]:
            print(f"    [{c.evidence_level} score={c.confidence:.1f}] {c.restaurant.name} ({c.restaurant.city}, {c.restaurant.distance_meters:.0f}m)")
    
    print(f"\nBreakfast foods ({len(pool.breakfast_foods)}): {pool.breakfast_foods}")
    print(f"Lunch/dinner foods ({len(pool.lunch_dinner_foods)}): {pool.lunch_dinner_foods}")
    print(f"Snack foods ({len(pool.snack_foods)}): {pool.snack_foods}")
    print(f"Sweet foods ({len(pool.sweet_foods)}): {pool.sweet_foods}")
    print(f"All places ({len(pool.all_places)}): {[p.name for p in pool.all_places]}")
    
    # Check what food_candidates keys exist
    print(f"\nFood candidates keys ({len(pool.food_candidates)}):")
    for key, cands in pool.food_candidates.items():
        print(f"  '{key}' -> {len(cands)} candidates")
    
    return pool

if __name__ == "__main__":
    # Test the failing destinations
    for dest, diet in [("Jaipur", "Vegetarian"), ("Paris", "No preference"), ("Bangkok", "Halal")]:
        try:
            inspect_pool(dest, diet)
        except Exception as e:
            print(f"ERROR for {dest}: {e}")
        print()
