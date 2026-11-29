"""All policy thresholds and their evidence, for the supplied teaching case only."""

POLICY = "02_trade_terms_and_returns_policy.pdf"
SOP = "03_cnf_agreement_and_sop.pdf"
SNAPSHOT = "2026-09-30"
NE_DAYS = 90
EXPIRED_DAYS = 90
TRANSIT_DAYS = 7
SETTLEMENT_DAYS = 30
MIN_RSL = 0.60
BLOCK_DAYS = 60
SCHEME_CAP = 0.03
STOCK_NORM = 2.5
OVERSTOCK_MONTHS = 4  # Planning screen, not a policy prohibition.
CDC_DAYS = 14  # Conservative return-to-CDC leg; onward freight is additional.
RULE_SOURCES = {
    "window": f"{POLICY}, p3 §5.2",
    "quantity": f"{POLICY}, p3 §5.5",
    "documents": f"{POLICY}, p3 §5.3–5.4",
    "prior_claim": f"{POLICY}, p4 §5.6",
    "sla": f"{POLICY}, p4 §5.6",
    "valuation": f"{POLICY}, p4 §5.7; case overview: SKU master PTS valuation convention",
    "rsl": f"{POLICY}, p4 §7.1–7.2 (batch-date denominator provisional)",
    "scheme": f"{POLICY}, p2 §4.3–4.4",
    "stock_norm": f"{POLICY}, p3 §4.5",
    "route": f"{SOP}, §2.5",
    "price": f"{POLICY}, p4 §6.3",
}
