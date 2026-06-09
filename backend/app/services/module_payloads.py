"""Deterministic module payload builders for Modules 4/5/6."""
from __future__ import annotations

from typing import Any


def _seed_from_text(text: str) -> int:
    h = 0
    for ch in text or "seed":
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return h or 131


def _noise(seed: int, i: int) -> float:
    # Deterministic pseudo-noise in [0, 1)
    x = ((seed + i * 17) * 1103515245 + 12345) & 0x7FFFFFFF
    return x / 0x7FFFFFFF


def _money(v: float, decimals: int = 2) -> str:
    return f"${v:,.{decimals}f}"


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except Exception:
        return default


def build_module_payloads(
    *,
    entities: dict[str, Any] | None,
    demand_adj: list[dict[str, Any]] | None,
    bom_impact: list[dict[str, Any]] | None,
    pva_rows: list[dict[str, Any]] | None,
    phase_multiplier: float,
    duration_days: int,
) -> dict[str, Any]:
    entities = entities or {}
    demand_adj = demand_adj or []
    bom_impact = bom_impact or []
    pva_rows = pva_rows or []

    avg_bom_delta = (
        sum(max(0.0, _safe_float(b.get("delta_pct"), 0.0)) for b in bom_impact) / len(bom_impact)
        if bom_impact
        else 8.5
    )
    avg_demand_drop = (
        sum(max(0.0, -_safe_float(d.get("pct_change"), 0.0)) for d in demand_adj) / len(demand_adj)
        if demand_adj
        else 12.0
    )

    severity = min(100.0, max(5.0, avg_bom_delta * 2.2 + avg_demand_drop * 1.6))
    route_risk = round(min(100.0, 12.0 + severity * 0.9), 1)
    margin = round(max(8.5, min(29.0, 26.0 - avg_bom_delta * 0.62 - avg_demand_drop * 0.24)), 1)
    coverage = int(max(76, min(98, round(96 - avg_demand_drop * 0.35 + avg_bom_delta * 0.1))))
    concentration = round(1.5 + severity / 70.0, 1)

    iterations = int(round(620 + severity * 4.4))
    converged_at = max(180, int(round(iterations * (0.88 + min(0.08, severity / 1200.0)))))

    seed = _seed_from_text(str(entities.get("summary") or entities.get("event_text") or "optimization"))

    scatter = []
    stress = severity / 100.0
    for i in range(420):
        cost = 1700 + _noise(seed + 21, i) * (520 + stress * 180)
        cov = 62 + _noise(seed + 29, i) * (34 - stress * 6)
        jitter = (_noise(seed + 33, i) - 0.5) * 2.2
        m = max(4.0, margin - (cost - 1750) / 70 + (cov - coverage) / 8 + jitter)
        scatter.append(
            {
                "cost": round(cost, 1),
                "coverage": round(cov, 1),
                "margin": round(m, 1),
                "is_optimal": False,
            }
        )
    scatter.append(
        {
            "cost": round(1800 + stress * 120, 1),
            "coverage": float(coverage),
            "margin": margin,
            "is_optimal": True,
        }
    )

    heatmap = []
    for x in range(11):
        for y in range(11):
            n = (_noise(seed + 41, x * 20 + y) - 0.5) * 1.1
            hm = max(0.0, margin - x * 1.35 - y * 0.78 + n)
            heatmap.append(
                {
                    "severity_pct": x * 20,
                    "demand_drop_pct": y * 5,
                    "margin": round(hm, 1),
                }
            )

    # Module 5 split allocation from bom + demand
    split_alloc = []
    if demand_adj and bom_impact:
        total_demand = sum(max(0.0, _safe_float(d.get("revised_demand"), 0.0)) for d in demand_adj)
        total_units = max(600000, int(round(total_demand * 85)))
        top_bom = bom_impact[:3]
        weights = [1 / (1 + max(0.0, _safe_float(b.get("delta_pct"), 0.0))) for b in top_bom]
        wsum = sum(weights) or 1.0
        demand_sorted = sorted(demand_adj, key=lambda d: _safe_float(d.get("revised_demand"), 0.0), reverse=True)
        top_markets = " + ".join(d.get("geo", "") for d in demand_sorted[:2]) or "Global allocation"
        colors = ["#3b82f6", "#a855f7", "#22c55e"]

        for i, b in enumerate(top_bom):
            pct = max(8, round(weights[i] / wsum * 100))
            post_price = _safe_float(str(b.get("post_price", "")).replace("$", ""), 4 + i * 0.35)
            split_alloc.append(
                {
                    "vendor": f"{b.get('supplier', 'Supplier')} - {b.get('component', 'Component')}",
                    "pct": pct,
                    "units": int(round(total_units * pct / 100)),
                    "price": f"{_money(post_price)}/unit",
                    "route": b.get("alt_supplier") or "Diversified routing",
                    "color": colors[i % len(colors)],
                    "coverage": top_markets,
                }
            )

    # Safe fallback if bom/demand sparse
    if not split_alloc:
        split_alloc = [
            {
                "vendor": "Primary Supplier",
                "pct": 50,
                "units": 1200000,
                "price": "$4.50/unit",
                "route": "Primary corridor",
                "color": "#3b82f6",
                "coverage": "Core markets",
            },
            {
                "vendor": "Secondary Supplier",
                "pct": 30,
                "units": 720000,
                "price": "$4.72/unit",
                "route": "Alternative corridor",
                "color": "#a855f7",
                "coverage": "Buffer markets",
            },
            {
                "vendor": "Tertiary Supplier",
                "pct": 20,
                "units": 480000,
                "price": "$4.89/unit",
                "route": "Domestic routing",
                "color": "#22c55e",
                "coverage": "Contingency",
            },
        ]

    negotiation_vendors = []
    for i, a in enumerate(split_alloc[:4]):
        cur = _safe_float(str(a.get("price", "")).replace("$", "").replace("/unit", ""), 4.5 + i * 0.2)
        target = max(0.1, cur * 0.93)
        walk = cur * 1.06
        negotiation_vendors.append(
            {
                "name": a.get("vendor", f"Vendor {i+1}"),
                "cur": f"{_money(cur)}/unit",
                "target": f"{_money(target)}/unit",
                "walk": f"{_money(walk)}/unit",
                "lever": (
                    f"Allocation {a.get('pct', 0)}% ({int(a.get('units', 0)):,} units). "
                    f"Coverage: {a.get('coverage', 'N/A')}. Route signal: {a.get('route', 'N/A')}."
                ),
            }
        )

    # Module 6 from pva rows
    labels = []
    grouped: dict[str, list[float]] = {}
    for row in pva_rows:
        event = str(row.get("event") or row.get("event_label") or "Event")
        dev = row.get("deviation_pct")
        if dev is None:
            continue
        grouped.setdefault(event, []).append(abs(_safe_float(dev)))
    if grouped:
        labels = list(grouped.keys())[-6:]

    supply_accuracy = []
    demand_accuracy = []
    for i, label in enumerate(labels):
        avg_dev = sum(grouped[label]) / max(1, len(grouped[label]))
        base = max(35.0, min(99.0, 100.0 - avg_dev))
        supply_accuracy.append(round(base - (1.4 if i % 2 else 0.0), 1))
        demand_accuracy.append(round(base - (0.0 if i % 2 else 1.6), 1))

    if not labels:
        labels = ["2024-04", "2024-07", "2024-11", "2025-01", "2025-03"]
        supply_accuracy = [86, 80, 82, 85, 88]
        demand_accuracy = [83, 85, 78, 82, 86]

    learn_events = []
    for row in (pva_rows[-8:] if pva_rows else []):
        dev = row.get("deviation_pct")
        acc = None if dev is None else max(35.0, min(99.0, 100.0 - abs(_safe_float(dev))))
        learn_events.append(
            {
                "time": str(row.get("event") or row.get("event_label") or "Event"),
                "desc": (
                    f"{row.get('metric', 'Metric')}: predicted {row.get('predicted', 0)}%, "
                    f"actual {row.get('actual', 'n/a')}%."
                ),
                "acc": None if acc is None else round(acc),
            }
        )

    weights_map: dict[str, list[float]] = {}
    for row in pva_rows:
        model = str(row.get("model") or row.get("model_used") or "General model")
        dev = row.get("deviation_pct")
        if dev is None:
            continue
        weights_map.setdefault(model, []).append(abs(_safe_float(dev)))

    weight_updates = []
    for model_name, vals in list(weights_map.items())[:6]:
        avg_dev = sum(vals) / max(1, len(vals))
        val = max(35, min(92, round(100 - avg_dev)))
        delta = round((10 - avg_dev) * 0.8)
        weight_updates.append(
            {
                "label": model_name,
                "val": val,
                "delta": f"{delta:+d}%",
                "dir": 0 if delta == 0 else (1 if delta > 0 else -1),
            }
        )

    if not weight_updates:
        weight_updates = [
            {"label": "GDP Elasticity", "val": 78, "delta": "+6%", "dir": 1},
            {"label": "I-O Cascade", "val": 74, "delta": "+3%", "dir": 1},
            {"label": "Trade Flow", "val": 71, "delta": "-2%", "dir": -1},
        ]

    trigger_monitor = {
        "threshold_pct": 10,
        "predicted_vs_actual": {
            "demand_signal": {
                "predicted": round(-avg_demand_drop, 1),
                "actual": round(-(avg_demand_drop * (1 + (phase_multiplier - 1) * 0.2)), 1),
            },
            "bom_signal": {
                "predicted": round(avg_bom_delta, 1),
                "actual": round(avg_bom_delta * (1 + duration_days / 720.0), 1),
            },
        },
    }

    module4 = {
        "kpis": {
            "margin_protected": margin,
            "demand_coverage": coverage,
            "route_risk_score": route_risk,
            "commodity_concentration": concentration,
            "severity": round(severity, 1),
        },
        "convergence": {
            "iterations": iterations,
            "converged_at": converged_at,
            "target_margin": margin,
        },
        "solution_scatter": scatter,
        "sensitivity_map": heatmap,
        "strategies": [
            {
                "rank": f"#{idx + 1}",
                "margin": round(max(8.0, margin - idx * 1.4), 1),
                "coverage": max(70, coverage - idx * 2 + (3 if idx == 1 else 0)),
                "opt": idx == 0,
                "detail": (
                    f"{entities.get('summary') or 'Scenario'}: allocate {a.get('pct', 0)}% to {a.get('vendor')}. "
                    f"{int(a.get('units', 0)):,} units via {a.get('route')}."
                ),
            }
            for idx, a in enumerate(split_alloc[:5])
        ],
    }

    module5 = {
        "split_alloc": split_alloc,
        "negotiation_vendors": negotiation_vendors,
        "deal_zone": [
            {
                "name": v["name"],
                "target_price_index": max(30, 40 + i * 8),
                "current_price_index": max(35, 50 + i * 8),
                "reliability": max(68, 94 - i * 4),
            }
            for i, v in enumerate(negotiation_vendors)
        ],
        "summary": {
            "total_units": int(sum(int(a.get("units", 0)) for a in split_alloc)),
            "largest_vendor_pct": max(int(a.get("pct", 0)) for a in split_alloc),
        },
    }

    module6 = {
        "accuracy": {
            "labels": labels,
            "supply": supply_accuracy,
            "demand": demand_accuracy,
        },
        "learn_events": learn_events,
        "weight_updates": weight_updates,
        "trigger_monitor": trigger_monitor,
    }

    return {
        "module4": module4,
        "module5": module5,
        "module6": module6,
    }
