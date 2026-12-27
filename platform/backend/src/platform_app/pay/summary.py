"""What the review page shows about the buyer and the delivery (F07)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

ADDRESS_FIELDS = (
    "street_address",
    "extended_address",
    "address_locality",
    "address_region",
    "postal_code",
    "address_country",
)


def buyer(checkout: dict[str, Any]) -> dict[str, str]:
    b = checkout.get("buyer") or {}
    name = " ".join(str(b[k]) for k in ("first_name", "last_name") if b.get(k))
    return {"name": name, "email": str(b.get("email") or "")}


def deliveries(checkout: dict[str, Any], price: Callable[[Any], str]) -> list[dict[str, Any]]:
    """One entry for each fulfillment group: the selected address and the selected option."""
    out = []
    for method in (checkout.get("fulfillment") or {}).get("methods") or []:
        dest = _by_id(method.get("destinations"), method.get("selected_destination_id"))
        address = [str(dest[k]) for k in ADDRESS_FIELDS if dest.get(k)]
        for group in method.get("groups") or []:
            option = _by_id(group.get("options"), group.get("selected_option_id"))
            total = _total(option)
            out.append(
                {
                    "address": address,
                    "option": str(option.get("title") or ""),
                    "price": "" if total is None else price(total),
                }
            )
    return out


def _by_id(items: Any, wanted: Any) -> dict[str, Any]:
    if wanted is None:
        return {}
    return next((x for x in items or [] if isinstance(x, dict) and x.get("id") == wanted), {})


def _total(option: dict[str, Any]) -> Any:
    totals = option.get("totals") or []
    return next((t.get("amount") for t in totals if t.get("type") == "total"), None)
