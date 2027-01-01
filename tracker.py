"""Offline, conservative reconciliation of synthetic ad intent, booking and payment records."""
from collections import Counter, defaultdict
from datetime import datetime
import argparse
import json
from pathlib import Path


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("at must be an offset-aware ISO timestamp")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("invalid timestamp") from None
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("timestamp must include UTC offset")
    return result


def indexed(data, collection, key):
    if collection not in data or not isinstance(data[collection], list):
        raise ValueError(f"missing or invalid {collection} collection")
    records = {}
    for record in data[collection]:
        if not isinstance(record, dict) or not isinstance(record.get(key), str) or not record[key]:
            raise ValueError(f"invalid {key}")
        if record[key] in records and record != records[record[key]]:
            raise ValueError(f"conflicting duplicate in {collection}")
        records[record[key]] = record
        timestamp(record.get("at"))
    return records


def positive_cents(value):
    return type(value) is int and value > 0


def valid_currency(value):
    return isinstance(value, str) and len(value) == 3 and value.isascii() and value.isalpha() and value.isupper()


def reconcile(data):
    """Return aggregate-only evidence; do not infer missing links or upload conversions."""
    if not isinstance(data, dict):
        raise ValueError("input must be a JSON object")
    intents = indexed(data, "intents", "intent_id")
    bookings = indexed(data, "bookings", "booking_id")
    payments = indexed(data, "payments", "payment_id")
    refunds = indexed(data, "refunds", "refund_id")
    by_intent = defaultdict(list)
    by_booking = defaultdict(list)
    by_payment = defaultdict(list)
    click_counts = Counter(i.get("click_id") for i in intents.values()
                           if isinstance(i.get("click_id"), str) and i["click_id"])
    for booking in bookings.values():
        ref = booking.get("intent_id")
        if not isinstance(ref, str):
            raise ValueError("booking intent_id must be a string")
        by_intent[ref].append(booking)
    for payment in payments.values():
        ref = payment.get("booking_id")
        if not isinstance(ref, str):
            raise ValueError("payment booking_id must be a string")
        if not positive_cents(payment.get("amount_cents")) or not valid_currency(payment.get("currency")):
            raise ValueError("payment requires positive integer cents and three-letter currency")
        by_booking[ref].append(payment)
    for refund in refunds.values():
        ref = refund.get("payment_id")
        if not isinstance(ref, str):
            raise ValueError("refund payment_id must be a string")
        if not positive_cents(refund.get("amount_cents")) or not valid_currency(refund.get("currency")):
            raise ValueError("refund requires positive integer cents and three-letter currency")
        by_payment[ref].append(refund)

    reasons = Counter()
    net = Counter()
    verified = 0
    for intent in intents.values():
        iid = intent["intent_id"]
        click = intent.get("click_id")
        if intent.get("consent") is not True:
            reasons["consent_not_granted"] += 1
            continue
        if not isinstance(click, str) or not click:
            reasons["click_missing"] += 1
            continue
        if click_counts[click] != 1:
            reasons["ambiguous_click"] += 1
            continue
        matches = by_intent[iid]
        if len(matches) != 1:
            reasons["booking_missing" if not matches else "ambiguous_booking"] += 1
            continue
        booking = matches[0]
        if booking.get("status") != "accepted":
            reasons["booking_not_accepted"] += 1
            continue
        if timestamp(booking["at"]) < timestamp(intent["at"]):
            reasons["invalid_temporal_order"] += 1
            continue
        candidates = by_booking[booking["booking_id"]]
        # Unknown/in-progress payment states are not final evidence.
        if any(p.get("status") not in {"completed", "declined", "failed", "cancelled"} for p in candidates):
            reasons["payment_not_final"] += 1
            continue
        completed = [p for p in candidates if p.get("status") == "completed"]
        if len(completed) != 1:
            reasons["payment_missing" if not completed else "ambiguous_payment"] += 1
            continue
        payment = completed[0]
        if timestamp(payment["at"]) < timestamp(booking["at"]):
            reasons["invalid_temporal_order"] += 1
            continue
        related = by_payment[payment["payment_id"]]
        if any(r.get("status") not in {"completed", "failed", "cancelled"} for r in related):
            reasons["refund_not_final"] += 1
            continue
        completed_refunds = [r for r in related if r.get("status") == "completed"]
        if any(r["currency"] != payment["currency"] or timestamp(r["at"]) < timestamp(payment["at"])
               for r in completed_refunds):
            reasons["refund_inconsistent"] += 1
            continue
        value = payment["amount_cents"] - sum(r["amount_cents"] for r in completed_refunds)
        if value <= 0:
            reasons["fully_refunded" if value == 0 else "excess_refund"] += 1
            continue
        net[payment["currency"]] += value
        verified += 1
    return {
        "proxy_intents": len(intents),
        "verified_paid_bookings": verified,
        "verified_net_cents_by_currency": dict(sorted(net.items())),
        "unverified_reasons": dict(sorted(reasons.items())),
        "unlinked_records": {
            "bookings": sum(b["intent_id"] not in intents for b in bookings.values()),
            "payments": sum(p["booking_id"] not in bookings for p in payments.values()),
            "refunds": sum(r["payment_id"] not in payments for r in refunds.values()),
        },
        "scope": "offline exact-link evidence only; not ad causation or a provider conversion upload",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="synthetic JSON event document")
    args = parser.parse_args()
    try:
        result = reconcile(json.loads(args.input.read_text(encoding="utf-8")))
    except (ValueError, OSError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
