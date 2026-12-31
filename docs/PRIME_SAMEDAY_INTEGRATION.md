# Prime Same-Day Integration — the moat spec (2026-12-31)

Vision §11 made doctrine. Validated against the live Prime API surface
(prime-api, api.primetransit.com). This is the cross-portfolio contract.

## Why nobody can copy this

Amazon same-day required $100B of warehouses. Ours requires none: inventory
is distributed across partner garages; couriers are distributed across Prime
fleets. The marketplace with no warehouses + the courier network with no
vehicles, vertically integrated. eBay/Etsy/Poshmark/Mercari have no courier
network; Amazon has no distributed peer inventory. Both halves already exist
in the portfolio — the integration is the product.

## Legal shape (from Prime's carrier-of-record doctrine)

- The FLEET is carrier of record for the delivery. Prime never brokers,
  never holds fares. Bargain is merchant of record for the PRODUCT only.
- Bargain purchases the delivery service on the buyer's behalf — the
  delivery-request is a standard Prime booking with declaredValueUsd set
  (goods-deliveries require it, > 0, hard gate in prime-api).
- Buyer PII minimization: courier sees pickup (seller) + dropoff (buyer)
  addresses only — the same data a carrier label would carry. Transactional
  necessity, disclosed in checkout copy.

## Validated Prime API surface (all live today)

- `POST /api/public/delivery-requests/estimate` — geocodes both ends,
  resolves fleet by code/id, service-zone gates, returns
  `{costUsd, miles, minutes, fleetPriced}`. fleetPriced=true means a fleet
  rate card priced it — i.e. COVERAGE CONFIRMED.
- `POST /api/public/delivery-requests` — creates the booking (guest surface;
  integration should use it server-to-server with a dedicated source tag).
- `GET /api/public/delivery-requests/fleets` — fleet discovery + pricing.
- Item-photo + claim-evidence endpoints exist — the trust machinery for
  courier-condition disputes is already built.

## The order flow

1. **Checkout** — buyer enters address at Stripe. v1 simplification: coverage
   check happens AFTER payment (post-purchase upgrade path), because Stripe
   checkout owns the address. Before charging, we only know the ZIP the buyer
   typed at the item page if we ask — so: ask. "Check if Get It Today is
   available" ZIP box on item pages in coverage metros. Optional, non-blocking.
2. **Payment confirmed** (webhook) — if buyer ZIP is in a coverage metro
   AND seller metro matches (v1: same-metro only), backend calls estimate
   with pickup=seller address / dropoff=buyer address.
3. **fleetPriced=true** → same-day path activates: delivery-request created
   with source tag `bargain-marketplace`, declaredValueUsd=item price,
   package details from listing category. Order fulfillmentTier flips to
   `same_day`; buyer+ seller both get the "a courier is coming" email instead
   of the carrier-tracking flow. Seller instruction changes from "ship in 2
   days" to "pack it — pickup window is today".
4. **fleetPriced=false / no fleet / timeout** → silent fallback to standard
   carrier tier, zero buyer friction. Same-day is an upgrade never a
   dependency — the standard path remains the default everywhere.
5. **Payout timing unchanged** — delivery confirmation drives payout release,
   exactly as carrier delivery does. Courier confirmation IS the delivery
   confirmation (stronger evidence than a scan).

## Money flow — DECISION POINT for owner

The fare has to be paid by someone. Options:
- **A. Buyer pays a visible same-day premium at checkout** ("Get It Today +$X")
  — needs pre-charge coverage check, so needs the ZIP-box flow. Recommended
  v2.
- **B. Platform absorbs the fare as launch marketing cost** (intercompany at
  rate card; Atlanta founding cohort only) — simplest v1, zero checkout
  complexity, bounded cost because cohort is bounded. Recommended v1.
- **C. Seller pays out of payout** — wrong incentive, DOA. Rejected.
Intercompany: Bargain↔Prime entries record per HQ rate card (accountant
skill) — nothing is free, even inside the portfolio.

## Failure modes (each is the product)

- **No courier accepts within the window** → auto-fallback: standard carrier,
  seller instructed to ship normally, buyer informed delivery upgraded-free
  to standard with apology. Never a dead order.
- **Seller not ready at pickup** → courier wait policy per fleet rate card;
  repeated failure = seller reliability hit (fix-before-strike applies).
- **Item damaged in courier transit** → Prime claims evidence flow exists;
  marketplace return policy covers buyer identically regardless of tier.
  The 30-day promise does not care how the box moved.

## v1 scope — deliberately narrow

- Atlanta metro only (Prime's real driver density)
- Single founding-fleet relationship before multi-fleet routing
- Same-metro buyer+seller pairs only
- Platform-absorbed fare (option B) capped at founding cohort size
- Manual verification of first 10 deliveries before automation deepens

## Build order

1. Bargain: `fulfillment_tier` plumbing (column exists), post-payment
   coverage check + Prime client service, fallback-safe order flow
2. Bargain: seller-facing "courier pickup" instructions variant in the
   dispatch UI + emails
3. Prime: integration source tag acceptance + any auth surface needed for
   server-to-server (the public guest surface may suffice — verify)
4. Bargain: item-page ZIP checker (pre-charge coverage, enables option A later)
5. Intercompany rate card entries in HQ accounting
