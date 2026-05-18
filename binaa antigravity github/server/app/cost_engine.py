"""
BINAA — Module M3: Cost Estimation Engine

Calculates construction cost estimates in Dinars Algériens (DA)
based on the buildable footprint from M2 and Algerian market rates.

═══════════════════════════════════════════════════════
ALGERIAN CONSTRUCTION COST MODEL
═══════════════════════════════════════════════════════

The estimate is broken into two major categories:

1. GROS ŒUVRES (Structural / Shell)
   Foundation, reinforced concrete frame, masonry walls,
   concrete slabs, staircase structure, waterproofing.
   → This is the "skeleton" of the house.

2. FINITION (Finishing)
   Plumbing, electrical, plastering, tiling/flooring,
   painting, doors, windows, kitchen/bathroom fixtures.
   → This makes the shell livable.

3. HAOUCH / COURTYARD
   The unbuilt area (setback + courtyard) still needs
   boundary walls and basic paving/landscaping.
   → Charged at a much lower rate than built area.

PRICING NOTES:
- All rates are per m² and represent 2024-2026 Algerian
  market ranges (min = economic, max = standard quality).
- Upper floors cost ~15% more due to scaffolding, pumping
  concrete to height, and structural reinforcement.
- These rates are stored as constants at the top of the
  file for easy adjustment by the admin/product team.

═══════════════════════════════════════════════════════
"""

from __future__ import annotations
import json


# ──────────────────────────────────────────────────────
#  CONFIGURABLE RATES (DA per m²)
#  Adjust these as market prices change.
# ──────────────────────────────────────────────────────

# Gros Œuvres (structure) — per m² of built area
GROS_OEUVRES_MIN = 35_000   # Economic / basic quality
GROS_OEUVRES_MAX = 45_000   # Standard quality

# Finition (finishing) — per m² of built area
FINITION_MIN = 25_000       # Economic finish
FINITION_MAX = 35_000       # Standard finish

# Haouch / Courtyard — per m² of unbuilt plot area
# Covers: boundary walls, basic paving, drainage
HAOUCH_RATE = 10_000

# Upper floor multiplier — additional cost factor for
# floors above RDC (scaffolding, concrete pumping, etc.)
UPPER_FLOOR_MULTIPLIER = 1.15   # +15%

# RDC always has a multiplier of 1.0 (baseline)
RDC_MULTIPLIER = 1.0


# ──────────────────────────────────────────────────────
#  MAIN ESTIMATION FUNCTION
# ──────────────────────────────────────────────────────

def calculate_estimate(
    total_footprint_m2: float,
    floors: int,
    budget: float,
    land_size: float | None = None,
) -> dict:
    """
    Calculate construction cost estimate for an Algerian house.

    Args:
        total_footprint_m2: Buildable footprint per floor (m²),
                            as calculated by M2 plan engine.
        floors: Number of upper floors (0 = R+0, 1 = R+1, 2 = R+2).
        budget: User's stated budget in DA.
        land_size: Total plot area (m²). If provided, used to
                   calculate haouch/courtyard costs.

    Returns:
        Dictionary with cost breakdown, totals, and budget status.

    ALGORITHM:
    ┌────────────────────────────────────────────────────────┐
    │ 1. Calculate RDC cost (footprint × base rates)        │
    │ 2. Calculate upper floor costs (× 1.15 multiplier)    │
    │ 3. Calculate haouch cost (unbuilt area × flat rate)    │
    │ 4. Sum all categories → min and max totals             │
    │ 5. Compare against user budget → status                │
    └────────────────────────────────────────────────────────┘
    """

    # ─── STEP 1: RDC (Ground Floor) ──────────────────────

    # Gros œuvres for RDC — includes foundation cost
    rdc_gros_min = total_footprint_m2 * GROS_OEUVRES_MIN * RDC_MULTIPLIER
    rdc_gros_max = total_footprint_m2 * GROS_OEUVRES_MAX * RDC_MULTIPLIER

    # Finition for RDC
    rdc_finition_min = total_footprint_m2 * FINITION_MIN
    rdc_finition_max = total_footprint_m2 * FINITION_MAX

    # ─── STEP 2: Upper Floors ────────────────────────────

    upper_gros_min = 0.0
    upper_gros_max = 0.0
    upper_finition_min = 0.0
    upper_finition_max = 0.0

    if floors > 0:
        # Each upper floor has the same footprint but costs
        # 15% more for structure (scaffolding, pumping, rebar)
        for _ in range(floors):
            upper_gros_min += total_footprint_m2 * GROS_OEUVRES_MIN * UPPER_FLOOR_MULTIPLIER
            upper_gros_max += total_footprint_m2 * GROS_OEUVRES_MAX * UPPER_FLOOR_MULTIPLIER

            # Finition cost is the same per floor (no height premium)
            upper_finition_min += total_footprint_m2 * FINITION_MIN
            upper_finition_max += total_footprint_m2 * FINITION_MAX

    # ─── STEP 3: Haouch / Courtyard ─────────────────────

    haouch_cost = 0.0
    haouch_area = 0.0

    if land_size and land_size > total_footprint_m2:
        # Unbuilt area = total plot minus the built footprint
        haouch_area = land_size - total_footprint_m2
        haouch_cost = haouch_area * HAOUCH_RATE

    # ─── STEP 4: Totals ─────────────────────────────────

    total_gros_min = rdc_gros_min + upper_gros_min
    total_gros_max = rdc_gros_max + upper_gros_max

    total_finition_min = rdc_finition_min + upper_finition_min
    total_finition_max = rdc_finition_max + upper_finition_max

    estimated_min = total_gros_min + total_finition_min + haouch_cost
    estimated_max = total_gros_max + total_finition_max + haouch_cost

    # Total built area across all floors
    total_built_m2 = total_footprint_m2 * (1 + floors)

    # Cost per m² (useful for user to compare with market)
    cost_per_m2_min = round(estimated_min / total_built_m2) if total_built_m2 > 0 else 0
    cost_per_m2_max = round(estimated_max / total_built_m2) if total_built_m2 > 0 else 0

    # ─── STEP 5: Budget Comparison ───────────────────────

    if budget >= estimated_max:
        budget_status = "comfortable"
        budget_message = "Votre budget est confortable pour ce projet."
    elif budget >= estimated_min:
        budget_status = "sufficient"
        budget_message = "Votre budget est suffisant (finition économique recommandée)."
    else:
        deficit = estimated_min - budget
        budget_status = "insufficient"
        budget_message = (
            f"Budget insuffisant. Il manque environ "
            f"{_format_da(deficit)} pour couvrir le coût minimum."
        )

    # ─── BUILD RESULT ────────────────────────────────────

    return {
        "estimated_min_cost": round(estimated_min),
        "estimated_max_cost": round(estimated_max),
        "cost_per_m2_min": cost_per_m2_min,
        "cost_per_m2_max": cost_per_m2_max,
        "total_built_m2": round(total_built_m2, 1),
        "breakdown": {
            "gros_oeuvres": {
                "label_fr": "Gros Œuvres (Structure)",
                "min": round(total_gros_min),
                "max": round(total_gros_max),
                "detail": f"RDC + {floors} étage(s)" if floors > 0 else "RDC uniquement",
            },
            "finition": {
                "label_fr": "Finition (Plomberie, Électricité, Revêtement)",
                "min": round(total_finition_min),
                "max": round(total_finition_max),
                "detail": f"{total_built_m2:.0f} m² au total",
            },
            "haouch": {
                "label_fr": "Haouch / Cour (Clôture, Pavage)",
                "cost": round(haouch_cost),
                "area_m2": round(haouch_area, 1),
                "detail": f"{haouch_area:.0f} m² non bâtis",
            },
        },
        "budget_status": budget_status,
        "budget_message": budget_message,
        "rates_used": {
            "gros_oeuvres_per_m2": f"{GROS_OEUVRES_MIN:,} – {GROS_OEUVRES_MAX:,} DA/m²",
            "finition_per_m2": f"{FINITION_MIN:,} – {FINITION_MAX:,} DA/m²",
            "haouch_per_m2": f"{HAOUCH_RATE:,} DA/m²",
            "upper_floor_multiplier": f"+{round((UPPER_FLOOR_MULTIPLIER - 1) * 100)}%",
        },
    }


# ──────────────────────────────────────────────────────
#  HELPER
# ──────────────────────────────────────────────────────

def _format_da(amount: float) -> str:
    """Format a DA amount with space separators (French convention)."""
    return f"{round(amount):,} DA".replace(",", " ")


# ──────────────────────────────────────────────────────
#  TEST RUN
# ──────────────────────────────────────────────────────

def test_run():
    """
    Verify the math against known scenarios.
    Run: py -m app.cost_engine
    """
    import sys
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    print("=" * 60)
    print("  BINAA -- Cost Estimation Engine -- Test Run")
    print("=" * 60)

    test_cases = [
        {
            "label": "120m2 footprint, R+1, 15M DA budget",
            "total_footprint_m2": 120,
            "floors": 1,
            "budget": 15_000_000,
            "land_size": 160,
        },
        {
            "label": "150m2 footprint, R+0, 8M DA budget (tight)",
            "total_footprint_m2": 150,
            "floors": 0,
            "budget": 8_000_000,
            "land_size": 200,
        },
        {
            "label": "200m2 footprint, R+2, 50M DA budget",
            "total_footprint_m2": 200,
            "floors": 2,
            "budget": 50_000_000,
            "land_size": 260,
        },
    ]

    for tc in test_cases:
        label = tc.pop("label")
        print(f"\n{'-' * 60}")
        print(f"  TEST: {label}")
        print(f"{'-' * 60}")

        result = calculate_estimate(**tc)
        print(json.dumps(result, indent=2, ensure_ascii=False))

        print(f"\n  >> Budget status: {result['budget_status']}")
        print(f"  >> {result['budget_message']}")

    print(f"\n{'=' * 60}")
    print("  All test cases completed.")
    print("=" * 60)


if __name__ == "__main__":
    test_run()
