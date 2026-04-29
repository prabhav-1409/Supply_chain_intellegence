"""Node 1: Entity Extraction Agent."""
import json
import logging
from app.services.llm import generate_structured
from app.services.mirofish.state import MiroFishState
from app.services.mirofish.prompts import ENTITY_EXTRACTION_SYSTEM, ENTITY_EXTRACTION_HUMAN

logger = logging.getLogger(__name__)

# Fallback entity extraction using keyword matching (no LLM required)
def _keyword_extract(event_text: str) -> dict:
    text_lower = event_text.lower()

    # Sector detection
    sector_keywords = {
        "oil_gas": ["oil", "gas", "petroleum", "opec", "strait", "hormuz", "pipeline", "fuel", "energy"],
        "semiconductor": ["chip", "semiconductor", "wafer", "tsmc", "fab", "silicon", "microchip"],
        "logistics": ["shipping", "port", "freight", "container", "cargo", "logistics", "suez", "canal"],
        "automotive": ["car", "auto", "vehicle", "ev", "toyota", "volkswagen", "ford"],
        "electronics": ["electronics", "phone", "laptop", "display", "battery", "iphone", "android"],
        "pharma": ["pharma", "drug", "medicine", "vaccine", "hospital", "health"],
        "agriculture": ["food", "wheat", "grain", "crop", "agriculture", "harvest"],
        "tourism": ["travel", "tourism", "airline", "hotel", "flight", "tourist"],
    }
    primary_sector = "oil_gas"
    for sector, kws in sector_keywords.items():
        if any(kw in text_lower for kw in kws):
            primary_sector = sector
            break

    # Country/region detection
    country_map = {
        "iran": "Iran", "china": "China", "india": "India", "usa": "USA",
        "united states": "USA", "taiwan": "Taiwan", "japan": "Japan",
        "germany": "Germany", "russia": "Russia", "ukraine": "Ukraine",
        "saudi": "Saudi Arabia", "uae": "UAE", "korea": "South Korea",
        "pakistan": "Pakistan", "israel": "Israel", "malaysia": "Malaysia",
    }
    affected = []
    for kw, name in country_map.items():
        if kw in text_lower:
            affected.append(name)
    if not affected:
        affected = ["UAE", "Saudi Arabia"]

    # Route detection
    routes = []
    if any(x in text_lower for x in ["hormuz", "persian gulf"]):
        routes.append("Strait of Hormuz")
    if any(x in text_lower for x in ["suez", "red sea"]):
        routes.append("Suez Canal")
    if any(x in text_lower for x in ["taiwan", "strait"]):
        routes.append("Taiwan Strait")
    if any(x in text_lower for x in ["malacca"]):
        routes.append("Strait of Malacca")

    # Severity
    high_words = ["war", "conflict", "attack", "sanction", "closure", "blockade", "disaster"]
    med_words = ["tension", "dispute", "tariff", "strike", "flood", "earthquake"]
    if any(w in text_lower for w in high_words):
        severity = "high"
        magnitude = 35.0
    elif any(w in text_lower for w in med_words):
        severity = "medium"
        magnitude = 20.0
    else:
        severity = "low"
        magnitude = 10.0

    # Event type
    event_type = "other"
    if any(w in text_lower for w in ["war", "conflict", "military", "attack"]):
        event_type = "conflict"
    elif any(w in text_lower for w in ["flood", "earthquake", "tsunami", "hurricane"]):
        event_type = "natural_disaster"
    elif any(w in text_lower for w in ["tariff", "trade", "sanction"]):
        event_type = "trade_policy"

    first_country = affected[0] if affected else "Unknown Region"
    return {
        "event_type": event_type,
        "primary_location": first_country,
        "affected_countries": affected[:4],
        "primary_sector": primary_sector,
        "secondary_sectors": [],
        "disrupted_routes": routes,
        "disruption_magnitude_pct": magnitude,
        "route_disruption_pct": magnitude,
        "severity": severity,
        "key_entities": affected[:3],
        "economic_keywords": [],
        "summary": event_text[:120],
    }


async def entity_extraction_node(state: MiroFishState) -> MiroFishState:
    event_text = state.get("event_text", "")
    errors = state.get("errors", [])
    stream_events = state.get("stream_events", [])

    stream_events.append("agent:entity_extraction:started")

    try:
        entities = await generate_structured(
            system=ENTITY_EXTRACTION_SYSTEM,
            user=ENTITY_EXTRACTION_HUMAN.format(event_text=event_text),
        )
        stream_events.append(f"agent:entity_extraction:done:{entities.get('severity','?')}")
        logger.info(f"Entity extraction: {entities.get('summary', '')}")
    except Exception as e:
        logger.warning(f"LLM entity extraction failed, using keyword fallback: {e}")
        entities = _keyword_extract(event_text)
        errors.append(f"entity_extraction_llm_failed: {str(e)[:80]}")
        stream_events.append("agent:entity_extraction:fallback")

    return {
        **state,
        "entities": entities,
        "entity_confidence": 0.85 if not errors else 0.60,
        "errors": errors,
        "stream_events": stream_events,
    }
