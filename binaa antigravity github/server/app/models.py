"""
BINAA — Pydantic Models (Request / Response)

All data contracts for the API are defined here.
Clean separation from route logic for maintainability.
"""

from pydantic import BaseModel, Field, field_validator
from typing import Literal, Any


# ──────────────────────────────────────────────
#  REQUEST MODELS
# ──────────────────────────────────────────────

class GenerateRequest(BaseModel):
    """
    Input payload for POST /generate.
    
    Every field includes validation rules matching Algerian 
    construction constraints. Error messages are in French
    for consistency with the frontend.
    """

    land_size: float = Field(
        ...,
        gt=50,
        le=5000,
        description="Superficie du terrain en m²",
        json_schema_extra={"example": 200}
    )

    budget: float = Field(
        ...,
        gt=1_000_000,
        le=500_000_000,
        description="Budget en Dinars Algériens (DA)",
        json_schema_extra={"example": 15_000_000}
    )

    floors: int = Field(
        ...,
        ge=0,
        le=2,
        description="Nombre d'étages (0 = R+0, 1 = R+1, 2 = R+2)",
        json_schema_extra={"example": 1}
    )

    family_size: int = Field(
        ...,
        ge=1,
        le=20,
        description="Nombre de membres de la famille",
        json_schema_extra={"example": 5}
    )

    # -- Custom validators for clearer French error messages --

    @field_validator("land_size")
    @classmethod
    def validate_land_size(cls, v):
        if v <= 50:
            raise ValueError("La superficie doit être supérieure à 50 m²")
        if v > 5000:
            raise ValueError("La superficie ne peut pas dépasser 5 000 m²")
        return v

    @field_validator("budget")
    @classmethod
    def validate_budget(cls, v):
        if v <= 1_000_000:
            raise ValueError("Le budget doit être supérieur à 1 000 000 DA")
        if v > 500_000_000:
            raise ValueError("Le budget ne peut pas dépasser 500 000 000 DA")
        return v

    @field_validator("floors")
    @classmethod
    def validate_floors(cls, v):
        if v not in (0, 1, 2):
            raise ValueError("Le nombre d'étages doit être 0 (R+0), 1 (R+1) ou 2 (R+2)")
        return v

    @field_validator("family_size")
    @classmethod
    def validate_family_size(cls, v):
        if v < 1:
            raise ValueError("La famille doit avoir au moins 1 membre")
        if v > 20:
            raise ValueError("Maximum 20 membres")
        return v


# ──────────────────────────────────────────────
#  RESPONSE MODELS
# ──────────────────────────────────────────────

class RoomOutput(BaseModel):
    """A single room in the generated plan."""
    room_type: str
    label_fr: str
    label_ar: str
    zone: str
    area_m2: float
    floor: int
    notes: str = ""


class FloorOutput(BaseModel):
    """All rooms on a single floor."""
    floor_number: int
    floor_label: str
    rooms: list[RoomOutput]
    total_room_area_m2: float
    circulation_area_m2: float
    total_floor_area_m2: float


class PlanSummary(BaseModel):
    """High-level metrics for the generated plan."""
    land_size_m2: float
    buildable_footprint_m2: float
    total_built_area_m2: float
    setback_deduction_percent: float
    floor_count: int


class CostBreakdownItem(BaseModel):
    """A single line in the cost breakdown."""
    label_fr: str
    min: int = 0
    max: int = 0
    cost: int = 0
    area_m2: float = 0
    detail: str = ""


class CostEstimateOutput(BaseModel):
    """Cost estimation from Module M3."""
    estimated_min_cost: int
    estimated_max_cost: int
    cost_per_m2_min: int
    cost_per_m2_max: int
    total_built_m2: float
    breakdown: dict
    budget_status: str
    budget_message: str
    rates_used: dict


class MaterialItemOutput(BaseModel):
    """A single material recommendation item."""
    category: str
    material: str
    note: str = ""


class MaterialRecommendationsBlock(BaseModel):
    """Categorized material lists (gros_oeuvres + finition)."""
    gros_oeuvres: list[MaterialItemOutput]
    finition: list[MaterialItemOutput]


class MaterialRecommendationOutput(BaseModel):
    """Material recommendations from Module M4."""
    package_level: str
    package_level_key: str
    description: str
    recommendations: MaterialRecommendationsBlock
    cost_saving_tips: list[str]


class GenerateResponseData(BaseModel):
    """Full plan + cost + material output from Modules M2, M3, and M4."""
    input_params: dict
    summary: PlanSummary
    floors: list[FloorOutput]
    warnings: list[str] = []
    cost_estimate: CostEstimateOutput | None = None
    material_recommendations: MaterialRecommendationOutput | None = None


class GenerateResponse(BaseModel):
    """
    Standard success response for POST /generate.
    Contains the full plan result from the generation engine.
    """
    status: Literal["success"] = "success"
    message: str = "Plan généré avec succès."
    data: GenerateResponseData


class ErrorDetail(BaseModel):
    """Single validation error detail."""
    field: str
    message: str


class ErrorResponse(BaseModel):
    """Standard error response format."""
    status: Literal["error"] = "error"
    message: str
    errors: list[ErrorDetail] = []
