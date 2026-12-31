export type Retailer = "walmart" | "target" | "best_buy";

export interface ExtractedProduct {
  retailer: Retailer;
  canonicalUrl: string;
  retailerItemId?: string;
  upc?: string;
  gtin?: string;
  mpn?: string;
  model?: string;
  brand?: string;
  title: string;
  price?: number;
  listPrice?: number;
  currency: "USD";
  imageUrl?: string;
  categoryHints: string[];
  condition?: string;
  extractionConfidence: number;
  extractorVersion: string;
}

export interface CompSample {
  item_id: string;
  title: string;
  price: number;
  sold_at: string | null;
  condition: string | null;
  url: string | null;
  image: string | null;
  best_offer: boolean | null;
}

export interface CompsBlock {
  source: string;
  lookback_days: number;
  sold_count: number;
  sold_count_30d: number;
  sales_per_day_30d: number;
  sell_through_estimate: number | null;
  median: number | null;
  p25: number | null;
  p75: number | null;
  min: number | null;
  max: number | null;
  latest_sold_at: string | null;
  price_cv: number | null;
  samples: CompSample[];
  product_condition?: string;
  product_condition_label?: string;
  comp_condition_state?: "matched" | "sparse" | "mixed" | string;
  comp_condition_label?: string;
  condition_match_count?: number;
  condition_counts?: Record<string, number>;
}

export interface ProfitBlock {
  buy_price: number;
  sell_price: number;
  platform_fee: number;
  fulfillment_fee: number;
  shipping_in: number;
  shipping_out: number;
  tax: number;
  return_risk_cost: number;
  total_costs: number;
  net_profit: number;
  roi: number;
  margin: number;
  break_even_sale_price: number;
  is_profitable: boolean;
}

export interface DealScore {
  score: number | null;
  cap_reason: string | null;
  factors: {
    profit_roi: number;
    demand_velocity: number;
    match_confidence: number;
    comp_sample_quality: number;
    price_stability: number;
  } | null;
}

export interface Quota {
  tier: string;
  used: number;
  limit: number;
  remaining: number;
  reset_at: string;
}

export interface AnalysisResult {
  analysis_id: string;
  status: string;
  product_key: string;
  cache: { state: "hit" | "miss" | "stale" | "negative"; age_seconds: number | null; force_refresh_cooled_down?: boolean; retry_after_seconds?: number };
  match: { confidence: number; method: string; query_used: string; explanation: string };
  comps: CompsBlock | null;
  profit: ProfitBlock | null;
  deal_score: DealScore;
  quota: Quota;
  degraded?: string;
  saved?: boolean;
}

export interface AnalyzePreferences {
  sell_platform: string;
  shipping_out: number;
  tax_rate: number;
  force_refresh: boolean;
  custom_query: string | null;
  buy_price?: number;
  sell_price?: number;
}

// ── message protocol (content script ↔ service worker) ──
export type Msg =
  | { type: "analyze"; product: ExtractedProduct; preferences?: Partial<AnalyzePreferences> }
  | { type: "correct-query"; analysisId: string; query: string }
  | { type: "save-analysis"; analysisId: string }
  | { type: "haul-create"; payload: Record<string, unknown> }
  | { type: "bolo-create"; payload: Record<string, unknown> }
  | { type: "get-auth" }
  | { type: "logout" }
  | { type: "start-pairing"; pairingToken: string; deviceLabel: string }
  | { type: "product-request"; product: ExtractedProduct; quantity?: number }
  | { type: "get-quota" };

export interface AuthState {
  authed: boolean;
  email?: string;
  tier?: string;
  pairing?: boolean;
}
