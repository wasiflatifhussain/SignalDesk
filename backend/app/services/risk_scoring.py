from typing import Any


SEVERITY = {"unavailable": 0, "low": 1, "moderate": 2, "elevated": 3, "high": 4}


def build_risk_drivers(risk_snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    candidates = [
        ("largest_holding", "Largest Holding Concentration", risk_snapshot["top_holding_concentration"]),
        ("top_three", "Top 3 Holdings Concentration", risk_snapshot["top_three_concentration"]),
        ("volatility", "Portfolio Volatility", risk_snapshot["annualized_volatility"]),
        ("drawdown", "Maximum Drawdown", risk_snapshot["maximum_drawdown"]),
    ]
    drivers = []
    for key, title, metric in candidates:
        drivers.append(
            {
                "key": key,
                "title": title,
                "value": metric["value"],
                "label": metric["label"],
                "description": metric["description"],
                "severity": SEVERITY.get(metric["label"], 0),
            }
        )
    return sorted(drivers, key=lambda item: item["severity"], reverse=True)
