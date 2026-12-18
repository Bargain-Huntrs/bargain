import type { ArbitrageDeal } from "@/lib/api";

/**
 * Most feed rows are retail discounts: ``sell_price`` is the merchant's
 * reference/list price, not a resale comp. Only the eBay arbitrage pipeline
 * carries fee/cost rows from sold-comparison pricing, so only those rows may
 * be presented as resale-profit estimates.
 */
export function hasResaleCompMath(deal: ArbitrageDeal): boolean {
  return (
    deal.sell_platform === "ebay" &&
    deal.platform_fee != null &&
    deal.total_costs != null &&
    deal.net_profit != null &&
    deal.roi != null
  );
}

export function dealSavings(deal: ArbitrageDeal): number {
  return deal.historical_avg && deal.historical_avg > deal.buy_price
    ? deal.historical_avg - deal.buy_price
    : 0;
}

export function dealDiscountPercent(deal: ArbitrageDeal): number {
  return deal.historical_avg && deal.historical_avg > deal.buy_price
    ? Math.round((1 - deal.buy_price / deal.historical_avg) * 100)
    : 0;
}
