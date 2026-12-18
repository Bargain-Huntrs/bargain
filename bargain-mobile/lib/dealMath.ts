import type { Deal } from '../services/api';

/**
 * Most feed rows are retail discounts: sell_price is the merchant reference
 * price, not a resale comp. Only eBay arbitrage rows with platform fees and
 * total costs came from the sold-comp profit pipeline.
 */
export function hasResaleCompMath(deal: Deal): boolean {
  return (
    deal.sell_platform === 'ebay' &&
    deal.platform_fee != null &&
    deal.total_costs != null &&
    deal.net_profit != null &&
    deal.roi != null
  );
}
