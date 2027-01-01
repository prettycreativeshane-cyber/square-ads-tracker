import copy
import unittest
from tracker import reconcile

def sample():
    return {
        "intents":[{"intent_id":"i1","consent":True,"click_id":"synthetic-click","at":"2026-01-01T09:00:00Z"}],
        "bookings":[{"booking_id":"b1","intent_id":"i1","status":"accepted","at":"2026-01-02T09:00:00Z"}],
        "payments":[{"payment_id":"p1","booking_id":"b1","status":"completed","amount_cents":10000,"currency":"USD","at":"2026-01-02T10:00:00Z"}],
        "refunds":[]
    }

class TrackerTests(unittest.TestCase):
    def test_exact_chain(self):
        result=reconcile(sample())
        self.assertEqual(result["verified_paid_bookings"],1)
        self.assertEqual(result["verified_net_cents_by_currency"],{"USD":10000})
        self.assertEqual(result["proxy_intents"],1)
    def test_no_consent(self):
        x=sample(); x["intents"][0]["consent"]=False
        r=reconcile(x); self.assertEqual(r["verified_paid_bookings"],0)
        self.assertEqual(r["proxy_intents"],1)
        self.assertEqual(r["unverified_reasons"]["consent_not_granted"],1)
    def test_missing_click(self):
        x=sample(); x["intents"][0]["click_id"]=""
        self.assertEqual(reconcile(x)["verified_paid_bookings"],0)
    def test_missing_payment(self):
        x=sample(); x["payments"]=[]
        self.assertEqual(reconcile(x)["verified_paid_bookings"],0)
    def test_identical_retry_is_deduped(self):
        x=sample(); x["payments"].append(copy.deepcopy(x["payments"][0]))
        self.assertEqual(reconcile(x)["verified_net_cents_by_currency"],{"USD":10000})
    def test_conflicting_retry_rejected(self):
        x=sample(); x["payments"].append(dict(x["payments"][0],amount_cents=11000))
        with self.assertRaises(ValueError): reconcile(x)
    def test_partial_refund(self):
        x=sample(); x["refunds"]=[{"refund_id":"r1","payment_id":"p1","status":"completed","amount_cents":2500,"currency":"USD","at":"2026-01-03T10:00:00Z"}]
        self.assertEqual(reconcile(x)["verified_net_cents_by_currency"],{"USD":7500})
    def test_full_refund(self):
        x=sample(); x["refunds"]=[{"refund_id":"r1","payment_id":"p1","status":"completed","amount_cents":10000,"currency":"USD","at":"2026-01-03T10:00:00Z"}]
        self.assertEqual(reconcile(x)["verified_paid_bookings"],0)
    def test_ambiguous_payments(self):
        x=sample(); x["payments"].append(dict(x["payments"][0],payment_id="p2"))
        self.assertEqual(reconcile(x)["verified_paid_bookings"],0)
        self.assertEqual(reconcile(x)["unverified_reasons"]["ambiguous_payment"],1)
    def test_ambiguous_intent_reuse(self):
        x=sample(); x["bookings"].append(dict(x["bookings"][0],booking_id="b2"))
        self.assertEqual(reconcile(x)["verified_paid_bookings"],0)
    def test_payment_before_booking(self):
        x=sample(); x["payments"][0]["at"]="2026-01-01T10:00:00Z"
        self.assertEqual(reconcile(x)["verified_paid_bookings"],0)
    def test_cancelled_booking(self):
        x=sample(); x["bookings"][0]["status"]="cancelled"
        self.assertEqual(reconcile(x)["verified_paid_bookings"],0)
    def test_refund_currency_disagreement(self):
        x=sample(); x["refunds"]=[{"refund_id":"r1","payment_id":"p1","status":"completed","amount_cents":50,"currency":"EUR","at":"2026-01-03T10:00:00Z"}]
        self.assertEqual(reconcile(x)["verified_paid_bookings"],0)
    def test_reused_click_is_ambiguous(self):
        x=sample(); x["intents"].append(dict(x["intents"][0],intent_id="i2"))
        self.assertEqual(reconcile(x)["verified_paid_bookings"],0)
    def test_pending_refund_is_hold(self):
        x=sample(); x["refunds"]=[{"refund_id":"r1","payment_id":"p1","status":"pending","amount_cents":50,"currency":"USD","at":"2026-01-03T10:00:00Z"}]
        self.assertEqual(reconcile(x)["verified_paid_bookings"],0)
