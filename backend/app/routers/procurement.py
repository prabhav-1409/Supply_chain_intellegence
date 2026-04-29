"""Module 5: Procurement Command Centre — KPIs, vendor health, live ticker."""
from fastapi import APIRouter
from datetime import datetime, timedelta
import random

router = APIRouter(prefix="/procurement", tags=["procurement"])

LIVE_EVENTS = [
    {"id": 0, "title": "Malaysia flooding disrupts Penang semiconductor fabs",
     "severity": "high", "region": "APAC", "impact": "Chip lead-times +3 weeks",
     "event_text": "Malaysia flooding severely disrupts semiconductor manufacturing in Penang, affecting TSMC and Intel fabs. 40% capacity reduction expected for 6 weeks."},
    {"id": 1, "title": "Iran–US ceasefire signals Hormuz reopening",
     "severity": "medium", "region": "Middle East", "impact": "Oil −8%",
     "event_text": "Iran and US reach ceasefire agreement, signaling potential reopening of the Strait of Hormuz. Oil tanker traffic expected to resume within 2 weeks."},
    {"id": 2, "title": "Taiwan Strait naval exercises escalate tensions",
     "severity": "critical", "region": "APAC", "impact": "Chip +22%, Electronics +15%",
     "event_text": "China conducts large-scale naval exercises in Taiwan Strait, severely disrupting semiconductor shipping lanes. TSMC production at risk."},
    {"id": 3, "title": "Red Sea Houthi attacks reroute 30% of global shipping",
     "severity": "high", "region": "Middle East", "impact": "Freight +45%",
     "event_text": "Houthi attacks in the Red Sea force major shipping companies to reroute around Cape of Good Hope, adding 14 days to Europe-Asia transit times."},
    {"id": 4, "title": "US imposes 25% tariffs on all Chinese electronics",
     "severity": "critical", "region": "North America", "impact": "Cost +25%",
     "event_text": "US government announces 25% blanket tariffs on all Chinese electronics effective immediately. Supply chain restructuring underway."},
    {"id": 5, "title": "Japan 7.4 earthquake disrupts Toyota supply chain",
     "severity": "high", "region": "APAC", "impact": "Auto −18%",
     "event_text": "7.4 magnitude earthquake near Nagoya disrupts Toyota and Honda supply chains. Automotive parts manufacturing at 40% capacity for estimated 3 weeks."},
]


@router.get("/live-events")
async def get_live_events():
    return {"events": LIVE_EVENTS}


@router.get("/kpis")
async def get_kpis():
    """Returns procurement dashboard KPIs."""
    return {
        "total_spend": {"value": 284_600_000, "change_pct": -3.2, "label": "Total Procurement Spend"},
        "active_vendors": {"value": 247, "change_pct": 2.1, "label": "Active Vendors"},
        "at_risk_contracts": {"value": 18, "change_pct": 12.5, "label": "At-Risk Contracts"},
        "savings_ytd": {"value": 12_400_000, "change_pct": 8.3, "label": "Savings YTD"},
        "on_time_delivery": {"value": 94.2, "change_pct": -1.1, "label": "On-Time Delivery %"},
        "supplier_diversity_score": {"value": 78, "change_pct": 4.2, "label": "Diversity Score"},
    }


@router.get("/vendor-health")
async def get_vendor_health():
    """Returns vendor risk/health scores."""
    vendors = [
        {"name": "Samsung Electronics", "region": "APAC",   "health": 82, "risk": "Medium", "spend_mn": 48.2},
        {"name": "TSMC",                "region": "APAC",   "health": 76, "risk": "High",   "spend_mn": 72.1},
        {"name": "Texas Instruments",   "region": "NA",     "health": 91, "risk": "Low",    "spend_mn": 31.4},
        {"name": "Foxconn",             "region": "APAC",   "health": 68, "risk": "High",   "spend_mn": 38.9},
        {"name": "Murata Mfg",          "region": "APAC",   "health": 88, "risk": "Low",    "spend_mn": 22.7},
        {"name": "BASF SE",             "region": "EMEA",   "health": 85, "risk": "Low",    "spend_mn": 19.3},
        {"name": "Infosys",             "region": "APAC",   "health": 90, "risk": "Low",    "spend_mn": 15.6},
        {"name": "Maersk",              "region": "EMEA",   "health": 71, "risk": "Medium", "spend_mn": 28.4},
    ]
    return {"vendors": vendors}
