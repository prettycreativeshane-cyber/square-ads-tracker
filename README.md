![Square Ads Tracker — Sleepy Hollow open tools](docs/banner.svg)

# Square Ads Tracker

**An offline reference implementation for distinguishing ad-intent proxies from paid booking evidence.** It is a small, dependency-free demonstration, not an integration with Square or Google Ads.

A booking-button click is not a sale. This tool reconciles four synthetic event collections using explicit IDs, recorded consent, timestamps and final payment/refund states. It reports aggregate counts and net payment evidence without generating conversion uploads or making network calls.

## Quick start

Requirements: Python 3.10+; no packages, account or API key.

```sh
python3 tracker.py examples/demo.json
python3 -m unittest discover -s tests -v
```

The bundled fictional dataset has **3 proxy intents, 1 verified paid booking and 6,000 net USD cents**. One intent lacked consent and another lacked a booking. Neither is counted as paid attribution. The example includes an $80 payment and $20 completed refund.

## Data contract

All four lists must be present (use an empty list if verified empty):

| List | Required evidence |
| --- | --- |
| intents | Unique intent_id, consent=true or false, click_id (empty permitted), offset-aware ISO at |
| bookings | Unique booking_id, intent_id, status, at |
| payments | Unique payment_id, booking_id, status, integer amount_cents > 0, ISO currency code, at |
| refunds | Unique refund_id, payment_id, status, positive integer amount_cents, matching currency, at |

Timestamps must include an offset. The demo accepts an intent consent boolean as supplied evidence, not independent proof of a legal consent system. It requires one exact non-reused click and booking path, an accepted booking, one completed payment, and nondecreasing timestamps. Partial completed refunds reduce the amount; full refunds are excluded, and pending or inconsistent refunds hold the result. Declined or failed attempts do not count as payments. Identical retries deduplicate; conflicting records reject the input. Unlinked records are counted separately. Monetary results are integer amounts grouped by currency, never converted or mixed.

## Scope and limitations

- **Synthetic data only.** Input IDs and amounts are fictional and use a simplified schema; this is not a Square event schema or actual Google Ads conversion format.
- The supplied booking and payment timestamps describe evidence events, not necessarily the appointment service time. This demonstration deliberately declines prepaid, split-payment, multi-booking, shared-click or otherwise ambiguous chains rather than attempting attribution.
- Proxy intents are observed events, not visits, unique customers, revenue, or consented audience size.
- “Verified” means that the given local records pass deterministic checks. It does not establish provider authenticity, causal ad impact, attribution-window policy, delivery, or actual paid visits. No real attributed sales have been validated with this project.
- No API calls, browser controls, conversion exports/uploads, tracking pixels, consent collection, live booking, payment changes or customer-data storage. Production adoption would need authoritative source coverage, legally reviewed consent, access controls, attribution-policy configuration and authorized independent validation. Incomplete or nonfinal source data can invalidate the result.

Independent project; not affiliated with or endorsed by Square, Block, or Google. MIT license.


Part of the [Sleepy Hollow OS](https://github.com/prettycreativeshane-cyber/sleepy-hollow-os) open tools collection. Build systems you own.

Independent educational reference; not affiliated with or endorsed by Square or Google.
