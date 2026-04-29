"""Module 1: Demand Forecasting endpoints."""
from fastapi import APIRouter, Query
from app.services.forecasting import get_full_forecast

router = APIRouter(prefix="/forecast", tags=["forecast"])


@router.get("/demand")
async def get_demand_forecast(
    category: str = Query("it_hardware", description="Commodity category"),
    shock_pct: float = Query(0.0, description="Demand shock %"),
    phase_mult: float = Query(1.0, description="Phase multiplier"),
    horizon_weeks: int = Query(12, ge=4, le=52, description="Forecast horizon in weeks"),
):
    return get_full_forecast(
        category=category,
        shock_pct=shock_pct,
        phase_mult=phase_mult,
        horizon_weeks=horizon_weeks,
    )


@router.get("/categories")
async def list_categories():
    return {"categories": ["it_hardware", "semiconductors", "logistics", "raw_materials"]}
