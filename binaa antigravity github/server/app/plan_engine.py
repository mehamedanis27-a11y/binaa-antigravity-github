"""
BINAA — Module M2: Rule-Based Plan Generation Engine

Generates a logical room breakdown and spatial footprint
based on Algerian housing norms. Pure math, no AI.

═══════════════════════════════════════════════════════
ALGERIAN HOUSING LOGIC — DESIGN RATIONALE
═══════════════════════════════════════════════════════

1. ZONING (الفصل بين المناطق)
   Algerian houses have a strict separation between:
   - PUBLIC zone: the Majlis (guest reception room) is placed
     near the entrance. Guests should NEVER see or pass through
     family spaces. A dedicated guest WC is adjacent.
   - SEMI-PUBLIC zone: kitchen and main living/family hall.
     The kitchen connects to both zones (serving guests and family).
   - PRIVATE zone: bedrooms and family bathrooms. Always the
     deepest part of the house or on upper floors.

2. HAOUCH (الحوش) — Courtyard / Setback
   Algerian plots always lose area to setbacks (municipal rules)
   and a rear courtyard (haouch). We model this as a percentage
   deduction from total land area. Smaller plots lose more
   proportionally (setbacks are fixed, not proportional).

3. VERTICAL EXPANSION (التوسع العمودي)
   Most Algerian families plan for R+1 or R+2 from day one.
   The structure is designed to support additional floors even
   if only the ground floor is built initially. When floors > 0,
   the public zone stays on RDC and private zone moves upstairs.

4. GARAGE
   A garage (min 15m²) is almost universal — it often doubles
   as a workshop or storage space. Always on the ground floor,
   accessible from the street.

5. STAIRCASE
   Each additional floor requires ~12-15m² per floor for the
   staircase (including landing). The staircase is placed
   centrally to serve as a transition between public and private.

═══════════════════════════════════════════════════════
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, asdict
from typing import Optional


# ──────────────────────────────────────────────────────
#  CONSTANTS — Algerian Architectural Rules
# ──────────────────────────────────────────────────────

# Minimum room areas (m²) — based on Algerian residential norms
MIN_AREAS = {
    "majlis":           16.0,   # Guest reception — cultural minimum
    "guest_wc":          2.5,   # Small WC adjacent to Majlis
    "kitchen":          10.0,   # Working kitchen
    "living":           14.0,   # Family living / séjour
    "master_bedroom":   14.0,   # Parents' room
    "bedroom":          12.0,   # Standard bedroom
    "bathroom":          5.0,   # Full bathroom (shower/tub + WC)
    "garage":           15.0,   # Single car + storage
    "hall_entry":        5.0,   # Entry vestibule
    "corridor":          0.0,   # Calculated as % of floor
    "staircase":        12.0,   # Per-floor staircase footprint
}

# Ideal room areas (m²) — what we target when space allows
IDEAL_AREAS = {
    "majlis":           22.0,
    "guest_wc":          3.0,
    "kitchen":          14.0,
    "living":           20.0,
    "master_bedroom":   16.0,
    "bedroom":          14.0,
    "bathroom":          6.0,
    "garage":           18.0,
    "hall_entry":        7.0,
    "staircase":        13.0,
}

# Display labels — French + Arabic for each room type
LABELS = {
    "majlis":           ("Majlis (Salon invités)", "المجلس"),
    "guest_wc":         ("WC invités", "مرحاض الضيوف"),
    "kitchen":          ("Cuisine", "مطبخ"),
    "living":           ("Séjour familial", "غرفة المعيشة"),
    "master_bedroom":   ("Chambre parentale", "غرفة الوالدين"),
    "bedroom":          ("Chambre", "غرفة نوم"),
    "bathroom":         ("Salle de bain", "حمام"),
    "garage":           ("Garage", "مرآب"),
    "hall_entry":       ("Hall d'entrée", "مدخل"),
    "corridor":         ("Circulation", "ممر"),
    "staircase":        ("Cage d'escalier", "درج"),
    "terrasse":         ("Terrasse", "شرفة"),
}

# Zone classification for each room type
ZONES = {
    "majlis":           "public",
    "guest_wc":         "public",
    "kitchen":          "semi-public",
    "living":           "semi-public",
    "master_bedroom":   "private",
    "bedroom":          "private",
    "bathroom":         "private",
    "garage":           "service",
    "hall_entry":       "circulation",
    "corridor":         "circulation",
    "staircase":        "circulation",
    "terrasse":         "service",
}

# Circulation overhead: corridors take this % of the usable floor area
CIRCULATION_RATIO = 0.12  # 12% typical for residential

# Haouch + setback deduction from total land
# Larger plots can afford a bigger courtyard
SETBACK_RULES = {
    # (max_land_size, deduction_ratio)
    # Checked in order — first match wins
    "tiers": [
        (100,  0.30),   # Small plots: 30% lost (setbacks dominate)
        (200,  0.25),   # Medium plots: 25% lost
        (350,  0.22),   # Large plots: 22% lost
        (9999, 0.20),   # Very large: 20% lost (haouch is generous)
    ]
}


# ──────────────────────────────────────────────────────
#  DATA STRUCTURES
# ──────────────────────────────────────────────────────

@dataclass
class Room:
    """A single room in the generated plan."""
    room_type: str          # Key from MIN_AREAS (e.g. "majlis")
    label_fr: str           # French display name
    label_ar: str           # Arabic display name
    zone: str               # public | semi-public | private | service | circulation
    area_m2: float          # Assigned area
    floor: int              # 0 = RDC, 1 = R+1, etc.
    notes: str = ""         # Optional annotation

    def to_dict(self) -> dict:
        return {
            "room_type": self.room_type,
            "label_fr": self.label_fr,
            "label_ar": self.label_ar,
            "zone": self.zone,
            "area_m2": round(self.area_m2, 1),
            "floor": self.floor,
            "notes": self.notes,
        }


@dataclass
class FloorPlan:
    """All rooms on a single floor."""
    floor_number: int
    rooms: list[Room] = field(default_factory=list)
    total_area: float = 0.0
    circulation_area: float = 0.0

    def to_dict(self) -> dict:
        return {
            "floor_number": self.floor_number,
            "floor_label": "RDC" if self.floor_number == 0 else f"R+{self.floor_number}",
            "rooms": [r.to_dict() for r in self.rooms],
            "total_room_area_m2": round(sum(r.area_m2 for r in self.rooms), 1),
            "circulation_area_m2": round(self.circulation_area, 1),
            "total_floor_area_m2": round(self.total_area, 1),
        }


@dataclass
class PlanResult:
    """Complete plan generation output."""
    input_params: dict
    land_size_m2: float
    buildable_footprint_m2: float
    total_built_area_m2: float
    setback_deduction_ratio: float
    floors: list[FloorPlan] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "input_params": self.input_params,
            "summary": {
                "land_size_m2": round(self.land_size_m2, 1),
                "buildable_footprint_m2": round(self.buildable_footprint_m2, 1),
                "total_built_area_m2": round(self.total_built_area_m2, 1),
                "setback_deduction_percent": round(self.setback_deduction_ratio * 100, 0),
                "floor_count": len(self.floors),
            },
            "floors": [f.to_dict() for f in self.floors],
            "warnings": self.warnings,
        }


# ──────────────────────────────────────────────────────
#  HELPER FUNCTIONS
# ──────────────────────────────────────────────────────

def _get_setback_ratio(land_size: float) -> float:
    """
    Determine the setback/haouch deduction ratio based on plot size.
    
    WHY: Algerian municipal setback rules are absolute distances
    (e.g. 3m front, 1.5m sides), so smaller plots lose a higher
    percentage of their area to setbacks. We model this with tiers.
    """
    for max_size, ratio in SETBACK_RULES["tiers"]:
        if land_size <= max_size:
            return ratio
    return 0.20  # Fallback


def _calc_num_bedrooms(family_size: int) -> int:
    """
    Determine number of bedrooms from family size.
    
    WHY: Algerian households often have larger families.
    Rule: ~2 people per bedroom, rounded up, minimum 1.
    The master bedroom is counted separately.
    
    Examples:
      1-2 members → 1 bedroom (master only, no extra)
      3-4 members → 1 extra bedroom + master = 2 total
      5-6 members → 2 extra + master = 3 total
      7-8 members → 3 extra + master = 4 total
    """
    if family_size <= 2:
        return 0  # Only master bedroom needed
    extra = math.ceil((family_size - 2) / 2)
    return extra  # Master is always added separately


def _calc_num_bathrooms(num_bedrooms: int, floors: int) -> int:
    """
    Determine number of family bathrooms.
    
    WHY: The guest WC is separate (public zone). Family bathrooms
    serve the private zone. Rule: 1 bathroom per 2-3 bedrooms,
    plus 1 per floor if multi-story.
    
    Note: This does NOT include the guest WC (counted separately).
    """
    base = max(1, math.ceil((num_bedrooms + 1) / 2))  # +1 for master
    if floors > 0:
        base = max(base, floors + 1)  # At least 1 per floor
    return base


def _make_room(room_type: str, area: float, floor: int, notes: str = "") -> Room:
    """Factory function to create a Room with auto-filled labels."""
    label_fr, label_ar = LABELS.get(room_type, (room_type, room_type))
    zone = ZONES.get(room_type, "other")
    return Room(
        room_type=room_type,
        label_fr=label_fr,
        label_ar=label_ar,
        zone=zone,
        area_m2=area,
        floor=floor,
        notes=notes,
    )


def _scale_room(room_type: str, available_budget_factor: float) -> float:
    """
    Scale a room between its minimum and ideal area based on
    how much space/budget is available.
    
    budget_factor: 0.0 = minimum, 1.0 = ideal, can exceed 1.0.
    """
    min_a = MIN_AREAS[room_type]
    ideal_a = IDEAL_AREAS.get(room_type, min_a)
    factor = max(0.0, min(1.5, available_budget_factor))  # Clamp 0–1.5
    return min_a + (ideal_a - min_a) * factor


# ──────────────────────────────────────────────────────
#  MAIN GENERATION ENGINE
# ──────────────────────────────────────────────────────

def generate_plan(
    land_size: float,
    budget: float,
    floors: int,
    family_size: int,
) -> PlanResult:
    """
    Rule-based plan generation engine.
    
    ALGORITHM OVERVIEW:
    ┌─────────────────────────────────────────────────┐
    │ 1. Calculate buildable footprint (land - setbacks)│
    │ 2. Determine room program (what rooms are needed)│
    │ 3. Distribute rooms across floors                │
    │ 4. Scale room sizes to fit available area        │
    │ 5. Add circulation (corridors, stairs)           │
    │ 6. Validate and warn if tight                    │
    └─────────────────────────────────────────────────┘
    
    Args:
        land_size: Total plot area in m²
        budget: Construction budget in DZD
        floors: Number of upper floors (0=R+0, 1=R+1, 2=R+2)
        family_size: Number of people living in the house
    
    Returns:
        PlanResult with complete room breakdown per floor.
    """

    warnings: list[str] = []
    input_params = {
        "land_size": land_size,
        "budget": budget,
        "floors": floors,
        "family_size": family_size,
    }

    # ─── STEP 1: Calculate Buildable Footprint ───────────

    # Deduct setbacks and haouch (courtyard) from total land
    setback_ratio = _get_setback_ratio(land_size)
    buildable_footprint = land_size * (1 - setback_ratio)

    # Total built area across all floors
    # Each upper floor has same footprint as ground floor
    total_floors = 1 + floors  # RDC + upper floors
    total_built_area = buildable_footprint * total_floors

    # ─── STEP 2: Determine Room Program ──────────────────

    num_extra_bedrooms = _calc_num_bedrooms(family_size)
    num_bathrooms = _calc_num_bathrooms(num_extra_bedrooms, floors)

    # Budget factor: how generously to size rooms
    # Based on budget per m² of built area
    # ~60,000 DA/m² = economic (factor 0), ~100,000 = standard (1.0)
    budget_per_m2 = budget / max(total_built_area, 1)
    budget_factor = max(0.0, min(1.5, (budget_per_m2 - 60000) / 40000))

    # ─── STEP 3: Build Room Lists per Floor ──────────────

    rdc_rooms: list[Room] = []      # Ground floor
    upper_rooms: list[Room] = []    # Upper floor(s)

    # --- GROUND FLOOR (RDC) — Always present ---

    # A. PUBLIC ZONE — Majlis + Guest WC (near entrance, always RDC)
    rdc_rooms.append(_make_room(
        "hall_entry",
        _scale_room("hall_entry", budget_factor),
        floor=0,
        notes="Vestibule d'entrée, première impression"
    ))
    rdc_rooms.append(_make_room(
        "majlis",
        _scale_room("majlis", budget_factor),
        floor=0,
        notes="Salon invités — accessible sans traverser les espaces familiaux"
    ))
    rdc_rooms.append(_make_room(
        "guest_wc",
        _scale_room("guest_wc", budget_factor),
        floor=0,
        notes="WC dédié invités, adjacent au Majlis"
    ))

    # B. GARAGE — Almost always present on RDC
    rdc_rooms.append(_make_room(
        "garage",
        _scale_room("garage", budget_factor),
        floor=0,
        notes="Garage / espace de rangement, accès rue"
    ))

    # C. SEMI-PUBLIC — Kitchen (always on RDC)
    rdc_rooms.append(_make_room(
        "kitchen",
        _scale_room("kitchen", budget_factor),
        floor=0,
        notes="Cuisine — connexion vers Majlis pour service et vers zone familiale"
    ))

    if floors == 0:
        # ─── R+0: Everything on ground floor ─────────

        # Living room on RDC
        rdc_rooms.append(_make_room(
            "living",
            _scale_room("living", budget_factor),
            floor=0,
            notes="Séjour familial — zone semi-publique"
        ))

        # Master bedroom on RDC
        rdc_rooms.append(_make_room(
            "master_bedroom",
            _scale_room("master_bedroom", budget_factor),
            floor=0,
            notes="Chambre parentale"
        ))

        # Extra bedrooms on RDC
        for i in range(num_extra_bedrooms):
            rdc_rooms.append(_make_room(
                "bedroom",
                _scale_room("bedroom", budget_factor),
                floor=0,
                notes=f"Chambre {i + 2}"
            ))

        # Bathrooms on RDC
        for i in range(num_bathrooms):
            rdc_rooms.append(_make_room(
                "bathroom",
                _scale_room("bathroom", budget_factor),
                floor=0,
                notes=f"Salle de bain {i + 1}"
            ))

    else:
        # ─── R+1 / R+2: Split public (RDC) / private (upper) ───

        # On RDC: add living + maybe 1 bedroom for elderly parents
        rdc_rooms.append(_make_room(
            "living",
            _scale_room("living", budget_factor),
            floor=0,
            notes="Séjour familial RDC"
        ))

        # If family is large (≥5), put a bedroom on RDC for elderly/parents
        if family_size >= 5:
            rdc_rooms.append(_make_room(
                "master_bedroom",
                _scale_room("master_bedroom", budget_factor),
                floor=0,
                notes="Chambre parentale RDC (parents âgés, accès sans escalier)"
            ))
            rdc_rooms.append(_make_room(
                "bathroom",
                _scale_room("bathroom", budget_factor),
                floor=0,
                notes="Salle de bain RDC (attenante chambre parentale)"
            ))
            # Deduct 1 bathroom and the master from what goes upstairs
            remaining_bathrooms = max(1, num_bathrooms - 1)
        else:
            remaining_bathrooms = num_bathrooms

        # Staircase on RDC (takes space on every floor it serves)
        rdc_rooms.append(_make_room(
            "staircase",
            _scale_room("staircase", budget_factor),
            floor=0,
            notes="Cage d'escalier — position centrale"
        ))

        # --- UPPER FLOOR(S) ---
        for floor_num in range(1, floors + 1):
            # Staircase arrival on upper floor
            upper_rooms.append(_make_room(
                "staircase",
                _scale_room("staircase", budget_factor),
                floor=floor_num,
                notes=f"Palier d'arrivée R+{floor_num}"
            ))

            # If master bedroom wasn't placed on RDC, put it on first upper floor
            if family_size < 5 and floor_num == 1:
                upper_rooms.append(_make_room(
                    "master_bedroom",
                    _scale_room("master_bedroom", budget_factor),
                    floor=floor_num,
                    notes="Chambre parentale"
                ))

            # Distribute extra bedrooms across upper floors
            # Simple: divide evenly, remainder goes to first upper floor
            bedrooms_this_floor = num_extra_bedrooms // floors
            if floor_num <= (num_extra_bedrooms % floors):
                bedrooms_this_floor += 1

            for i in range(bedrooms_this_floor):
                bedroom_num = i + 2 if floor_num == 1 else i + 2 + (bedrooms_this_floor * (floor_num - 1))
                upper_rooms.append(_make_room(
                    "bedroom",
                    _scale_room("bedroom", budget_factor),
                    floor=floor_num,
                    notes=f"Chambre {bedroom_num}"
                ))

            # Bathrooms on upper floors
            baths_this_floor = remaining_bathrooms // floors
            if floor_num <= (remaining_bathrooms % floors):
                baths_this_floor += 1

            for i in range(baths_this_floor):
                upper_rooms.append(_make_room(
                    "bathroom",
                    _scale_room("bathroom", budget_factor),
                    floor=floor_num,
                    notes=f"Salle de bain R+{floor_num}"
                ))

            # Living space on upper floor if R+2 (second upper gets its own living)
            if floors >= 2 and floor_num == 2:
                upper_rooms.append(_make_room(
                    "living",
                    _scale_room("living", budget_factor * 0.8),  # Slightly smaller
                    floor=floor_num,
                    notes="Séjour familial R+2"
                ))

    # ─── STEP 4: Scale Rooms to Fit Available Area ───────

    # Calculate total room area per floor and check against footprint

    def _build_floor(floor_num: int, rooms: list[Room]) -> FloorPlan:
        """
        Fit rooms into the floor's buildable footprint.
        If rooms exceed space, scale them down proportionally.
        If rooms have room to spare, they keep their sizes.
        """
        room_total = sum(r.area_m2 for r in rooms)
        # Circulation (corridors) = 12% of the footprint
        circ_area = buildable_footprint * CIRCULATION_RATIO
        usable_area = buildable_footprint - circ_area

        if room_total > usable_area:
            # Rooms don't fit → scale DOWN proportionally
            scale = usable_area / room_total
            for r in rooms:
                r.area_m2 = max(MIN_AREAS.get(r.room_type, 4), r.area_m2 * scale)

            # Check if even at minimums we exceed
            min_total = sum(MIN_AREAS.get(r.room_type, 4) for r in rooms)
            if min_total > usable_area:
                warnings.append(
                    f"⚠ Le RDC est très serré ({min_total:.0f}m² de pièces "
                    f"pour {usable_area:.0f}m² disponibles). "
                    f"Envisagez un terrain plus grand ou un étage supplémentaire."
                    if floor_num == 0 else
                    f"⚠ Le R+{floor_num} est très serré. "
                    f"Les pièces sont réduites au minimum."
                )

        floor_plan = FloorPlan(
            floor_number=floor_num,
            rooms=rooms,
            total_area=buildable_footprint,
            circulation_area=circ_area,
        )

        # ── Fill remaining area with Terrasse ──────────────
        # If rooms + circulation don't fill the floor footprint,
        # the 2D canvas in the frontend looks broken/empty.
        # Automatically add a Terrasse to use the remaining space.
        actual_room_total = sum(r.area_m2 for r in rooms)
        remaining = buildable_footprint - (actual_room_total + circ_area)

        if remaining > 5.0:
            terrasse = _make_room(
                "terrasse",
                round(remaining, 1),
                floor=floor_num,
                notes="Terrasse — espace restant sur la dalle"
            )
            rooms.append(terrasse)

        return floor_plan

    # Build RDC
    result_floors: list[FloorPlan] = []
    result_floors.append(_build_floor(0, rdc_rooms))

    # Build upper floors
    if floors > 0:
        for floor_num in range(1, floors + 1):
            floor_rooms = [r for r in upper_rooms if r.floor == floor_num]
            if floor_rooms:
                result_floors.append(_build_floor(floor_num, floor_rooms))

    # ─── STEP 5: Final Summary ───────────────────────────

    actual_total_built = sum(f.total_area for f in result_floors)

    return PlanResult(
        input_params=input_params,
        land_size_m2=land_size,
        buildable_footprint_m2=buildable_footprint,
        total_built_area_m2=actual_total_built,
        setback_deduction_ratio=setback_ratio,
        floors=result_floors,
        warnings=warnings,
    )


# ──────────────────────────────────────────────────────
#  TEST RUN — Execute directly: python -m app.plan_engine
# ──────────────────────────────────────────────────────

def test_run():
    """
    Run the engine with sample Algerian scenarios and print results.
    Uses ASCII-safe characters for Windows console compatibility.
    """
    import sys
    # Force UTF-8 output on Windows
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    print("=" * 60)
    print("  BINAA -- Plan Generation Engine -- Test Run")
    print("=" * 60)

    test_cases = [
        {
            "label": "Small family, R+0, 120m2 plot",
            "land_size": 120, "budget": 8_000_000,
            "floors": 0, "family_size": 3,
        },
        {
            "label": "Medium family, R+1, 200m2 plot",
            "land_size": 200, "budget": 15_000_000,
            "floors": 1, "family_size": 5,
        },
        {
            "label": "Large family, R+2, 300m2 plot",
            "land_size": 300, "budget": 35_000_000,
            "floors": 2, "family_size": 8,
        },
    ]

    for tc in test_cases:
        label = tc.pop("label")
        print(f"\n{'-' * 60}")
        print(f"  TEST: {label}")
        print(f"{'-' * 60}")

        result = generate_plan(**tc)
        output = result.to_dict()
        print(json.dumps(output, indent=2, ensure_ascii=False))

        if output["warnings"]:
            print("\n  WARNINGS:")
            for w in output["warnings"]:
                print(f"    {w}")

    print(f"\n{'=' * 60}")
    print("  All test cases completed.")
    print("=" * 60)


if __name__ == "__main__":
    test_run()

