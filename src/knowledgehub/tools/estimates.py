from decimal import Decimal, ROUND_HALF_UP

from .data import load_data
from .schemas import EstimateInput


def money(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_repair_estimate(damage_type: str, vehicle_type: str, severity: str):
    request = EstimateInput(damage_type=damage_type, vehicle_type=vehicle_type, severity=severity)
    card = load_data("rate_card.json")
    damage = card["damage_types"][request.damage_type]
    if not damage["parts"] and not damage["labour_hours"]:
        return {"ok": False, "error_code": "ESTIMATE_UNAVAILABLE",
                "message": "No repair rates are available for this damage type."}

    multiplier = Decimal(str(card["severity_multiplier"][request.severity]))
    parts = {name: money(Decimal(price) * multiplier) for name, price in damage["parts"].items()}
    hours = Decimal(str(damage["labour_hours"]))
    rate = card["labour_rate_per_hour"][request.vehicle_type]
    labour = money(hours * rate * multiplier)
    subtotal = sum(parts.values(), labour)
    tax = money(subtotal * Decimal(str(card["tax_rate"])))
    line_items = [{"item": name, "amount": float(amount)} for name, amount in parts.items()]
    line_items.append({"item": "labour", "amount": float(labour)})
    return {
        "ok": True,
        "currency": card["currency"],
        "line_items": line_items,
        "parts": float(sum(parts.values())),
        "labour": float(labour),
        "tax": float(tax),
        "total": float(subtotal + tax),
        "assumptions": {
            "rate_card": card["rate_card_id"],
            "version": card["version"],
            "base_labour_hours": float(hours),
            "hourly_rate": rate,
            "severity_multiplier": float(multiplier),
            "tax_rate": card["tax_rate"],
            "note": card["calculation_note"],
        },
    }
