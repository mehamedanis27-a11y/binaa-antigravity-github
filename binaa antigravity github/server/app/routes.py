"""
BINAA — API Routes

All endpoint definitions live here, separated from
the FastAPI app factory for clean modularity.

POST /generate calls M2 (plan) → M3 (cost estimation) → M4 (materials).
"""

import logging
from fastapi import APIRouter, HTTPException

from .models import (
    GenerateRequest,
    GenerateResponse,
    GenerateResponseData,
    CostEstimateOutput,
)
from .plan_engine import generate_plan as run_plan_engine
from .cost_engine import calculate_estimate as run_cost_engine
from .material_engine import get_material_recommendations as run_material_engine

logger = logging.getLogger("binaa.routes")

# ── Router ──
router = APIRouter()


@router.post(
    "/generate",
    response_model=GenerateResponse,
    summary="Générer un plan de maison",
    description=(
        "Reçoit les paramètres utilisateur (terrain, budget, étages, famille) "
        "et génère un plan complet avec répartition des pièces, estimation "
        "des coûts, et zoning algérien (Majlis, Haouch)."
    ),
    responses={
        200: {"description": "Plan généré avec succès"},
        422: {"description": "Erreur de validation des données"},
        500: {"description": "Erreur interne du serveur"},
    },
)
async def generate_plan(request: GenerateRequest):
    """
    POST /generate — Full generation pipeline.

    Pipeline:
      1. Validate input (Pydantic — already done by FastAPI)
      2. Log the request
      3. Call M2 Plan Generation Engine → room layout
      4. Call M3 Cost Estimation Engine → cost breakdown
      5. Return combined result
    """

    # ── Log received data ──
    logger.info("━" * 50)
    logger.info("📥  Nouvelle demande de génération reçue")
    logger.info(f"   📐 Terrain    : {request.land_size} m²")
    logger.info(f"   💰 Budget     : {request.budget:,.0f} DA")
    logger.info(f"   🏗️  Étages     : R+{request.floors}")
    logger.info(f"   👥 Famille    : {request.family_size} membres")
    logger.info("━" * 50)

    # ── M2: Plan Generation Engine ──
    plan_result = run_plan_engine(
        land_size=request.land_size,
        budget=request.budget,
        floors=request.floors,
        family_size=request.family_size,
    )
    plan_dict = plan_result.to_dict()

    logger.info(f"✅ Plan généré : {plan_dict['summary']['floor_count']} étage(s), "
                f"{plan_dict['summary']['total_built_area_m2']} m² construits")

    if plan_result.warnings:
        for w in plan_result.warnings:
            logger.warning(f"   ⚠ {w}")

    # ── M3: Cost Estimation Engine ──
    cost_result = run_cost_engine(
        total_footprint_m2=plan_result.buildable_footprint_m2,
        floors=request.floors,
        budget=request.budget,
        land_size=request.land_size,
    )

    logger.info(f"💰 Coût estimé : {cost_result['estimated_min_cost']:,} – "
                f"{cost_result['estimated_max_cost']:,} DA")
    logger.info(f"   📊 Statut budget : {cost_result['budget_status']}")

    # ── M4: Material Recommendation Engine ──
    material_result = run_material_engine(
        budget_status=cost_result["budget_status"],
        total_floor_area_m2=cost_result["total_built_m2"],
    )

    logger.info(f"🧱 Matériaux : Pack {material_result['package_level']} "
                f"({len(material_result['recommendations']['gros_oeuvres'])} gros œuvres, "
                f"{len(material_result['recommendations']['finition'])} finition)")

    # ── Build combined response ──
    response_data = plan_dict
    response_data["cost_estimate"] = cost_result
    response_data["material_recommendations"] = material_result

    return GenerateResponse(
        status="success",
        message="Plan généré avec succès.",
        data=GenerateResponseData(**response_data),
    )


# ── Health Check ──
@router.get(
    "/health",
    summary="Vérification de l'état du serveur",
    tags=["System"],
)
async def health_check():
    """Simple health check — useful for monitoring and frontend connection tests."""
    return {"status": "ok", "service": "binaa-api-gateway", "version": "1.0.0"}
