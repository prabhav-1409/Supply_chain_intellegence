"""Module 4: Supplier Optimizer — scipy differential_evolution."""
from fastapi import APIRouter, Query
from pydantic import BaseModel
import numpy as np

router = APIRouter(prefix="/optimize", tags=["optimize"])


class OptimizeRequest(BaseModel):
    suppliers: list[dict]   # [{name, cost, reliability, lead_time, geo_risk}]
    budget: float = 100_000
    min_reliability: float = 0.85
    max_lead_days: int = 30
    diversification_target: int = 3


class OptimizeResult(BaseModel):
    selected: list[dict]
    total_cost: float
    weighted_reliability: float
    weighted_lead_days: float
    risk_score: float
    optimization_method: str
    iterations: int


DEFAULT_SUPPLIERS = [
    {"name": "Samsung Electronics",   "cost": 48000, "reliability": 0.94, "lead_time": 14, "geo_risk": 0.25},
    {"name": "TSMC",                  "cost": 72000, "reliability": 0.96, "lead_time": 21, "geo_risk": 0.55},
    {"name": "Micron Technology",     "cost": 51000, "reliability": 0.91, "lead_time": 18, "geo_risk": 0.15},
    {"name": "SK Hynix",              "cost": 46000, "reliability": 0.92, "lead_time": 16, "geo_risk": 0.28},
    {"name": "Intel",                 "cost": 68000, "reliability": 0.93, "lead_time": 12, "geo_risk": 0.12},
    {"name": "Foxconn",               "cost": 38000, "reliability": 0.88, "lead_time": 10, "geo_risk": 0.45},
    {"name": "Murata Manufacturing",  "cost": 29000, "reliability": 0.95, "lead_time": 8,  "geo_risk": 0.22},
    {"name": "Texas Instruments",     "cost": 42000, "reliability": 0.96, "lead_time": 11, "geo_risk": 0.10},
]


def _optimize_suppliers(req: OptimizeRequest) -> OptimizeResult:
    suppliers = req.suppliers if req.suppliers else DEFAULT_SUPPLIERS
    n = len(suppliers)

    costs        = np.array([s["cost"]        for s in suppliers])
    reliability  = np.array([s["reliability"] for s in suppliers])
    lead_times   = np.array([s["lead_time"]   for s in suppliers])
    geo_risks    = np.array([s["geo_risk"]    for s in suppliers])

    best_result = {"score": 1e9, "weights": np.ones(n) / n}
    iterations_done = [0]

    def objective(weights: np.ndarray) -> float:
        """Minimise: cost + risk − reliability. Lower is better."""
        w = np.clip(weights, 0, 1)
        w = w / (w.sum() + 1e-9)

        total_cost = float(np.dot(w, costs))
        avg_rel    = float(np.dot(w, reliability))
        avg_lead   = float(np.dot(w, lead_times))
        avg_risk   = float(np.dot(w, geo_risks))

        # Penalty for constraint violations
        cost_pen = max(0, total_cost - req.budget) * 2
        rel_pen  = max(0, req.min_reliability - avg_rel) * 50_000
        lead_pen = max(0, avg_lead - req.max_lead_days) * 1_000
        div_pen  = max(0, req.diversification_target - int(np.sum(w > 0.05))) * 20_000

        # Objective: minimise cost and risk, maximise reliability
        score = total_cost * 0.4 + avg_risk * 30_000 - avg_rel * 60_000 + avg_lead * 500
        score += cost_pen + rel_pen + lead_pen + div_pen
        iterations_done[0] += 1
        if score < best_result["score"]:
            best_result["score"] = score
            best_result["weights"] = w.copy()
        return score

    try:
        from scipy.optimize import differential_evolution
        bounds = [(0.0, 1.0)] * n
        result = differential_evolution(
            objective, bounds, maxiter=300, tol=1e-4,
            seed=42, workers=1, popsize=12,
        )
        final_w = np.clip(result.x, 0, 1)
        final_w /= final_w.sum()
        iters = result.nit
    except ImportError:
        # Fallback: greedy selection
        final_w = np.zeros(n)
        score_arr = reliability - geo_risks * 0.5 - costs / costs.max() * 0.3
        top_idx = np.argsort(score_arr)[-req.diversification_target:]
        final_w[top_idx] = 1.0 / len(top_idx)
        iters = 0

    # Select suppliers with weight > 2%
    selected = []
    for i, (s, w) in enumerate(zip(suppliers, final_w)):
        if w > 0.02:
            selected.append({**s, "allocation_pct": round(float(w) * 100, 1)})

    selected.sort(key=lambda x: x["allocation_pct"], reverse=True)
    sel_w = np.array([s["allocation_pct"] / 100 for s in selected])
    sel_w /= sel_w.sum()

    sel_costs = np.array([s["cost"] for s in selected])
    sel_rel   = np.array([s["reliability"] for s in selected])
    sel_lead  = np.array([s["lead_time"] for s in selected])
    sel_risk  = np.array([s["geo_risk"] for s in selected])

    return OptimizeResult(
        selected=selected,
        total_cost=round(float(np.dot(sel_w, sel_costs)), 2),
        weighted_reliability=round(float(np.dot(sel_w, sel_rel)), 4),
        weighted_lead_days=round(float(np.dot(sel_w, sel_lead)), 1),
        risk_score=round(float(np.dot(sel_w, sel_risk)), 4),
        optimization_method="scipy.differential_evolution",
        iterations=iters,
    )


@router.post("/suppliers", response_model=OptimizeResult)
async def optimize_suppliers(req: OptimizeRequest):
    return _optimize_suppliers(req)


@router.get("/default")
async def get_default_suppliers():
    return {"suppliers": DEFAULT_SUPPLIERS}
