// One data plane — the same FastAPI the site calls:
//
//   https://api.bargainhuntrs.com/api/v1/*
//
// Public reads (deals feed, retailers, affiliate click-out) need no auth.
// Auth = the self-issued JWT from POST /api/v1/auth/login (Bearer header);
// access tokens live 1h, refreshed via POST /api/v1/auth/refresh with the
// 14-day refresh token (see services/auth.ts).

export const API_BASE = 'https://api.bargainhuntrs.com';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

/**
 * Registered by services/auth.ts — mints a fresh access token after the API
 * rejects the current one (rotated/revoked between the client's expiry
 * checks). Kept as a callback so this module stays free of auth imports:
 * auth.ts already depends on api.ts and a cycle would break boot.
 */
let tokenRefresher: (() => Promise<string | null>) | null = null;

export function setTokenRefresher(fn: () => Promise<string | null>): void {
  tokenRefresher = fn;
}

async function parse(res: Response): Promise<any> {
  const text = await res.text();
  try {
    return text ? JSON.parse(text) : {};
  } catch {
    return {};
  }
}

const TIMEOUT_MS = 20000;

async function timedFetch(url: string, init: RequestInit): Promise<Response> {
  const controller = new AbortController();
  const t = setTimeout(() => controller.abort(), TIMEOUT_MS);
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (e: any) {
    if (e?.name === 'AbortError') throw new ApiError(0, 'Connection timed out — check your network.');
    throw e;
  } finally {
    clearTimeout(t);
  }
}

/** JSON call against api.bargainhuntrs.com. Throws ApiError with FastAPI's `detail`. */
export async function api<T = any>(
  path: string,
  opts: { method?: string; body?: unknown; token?: string | null } = {},
  retried = false,
): Promise<T> {
  const res = await timedFetch(`${API_BASE}${path}`, {
    method: opts.method || (opts.body !== undefined ? 'POST' : 'GET'),
    headers: {
      'Content-Type': 'application/json',
      ...(opts.token ? { Authorization: `Bearer ${opts.token}` } : {}),
    },
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
  });
  const data = await parse(res);
  if (!res.ok) {
    // One silent refresh-and-retry on 401 — the access token can be rejected
    // before its clock expiry (server-side rotation/revoke, device skew), and
    // a dead token shouldn't surface as a user-visible failure while the
    // refresh token is still good. A throw from the refresher (network) or a
    // null (revoked refresh) falls through to the original 401.
    if (res.status === 401 && opts.token && tokenRefresher && !retried) {
      const fresh = await tokenRefresher().catch(() => null);
      if (fresh && fresh !== opts.token) {
        return api<T>(path, { ...opts, token: fresh }, true);
      }
    }
    // FastAPI detail can be a string or a list of {msg} validation objects.
    const detail = data?.detail;
    const msg =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map((d: any) => d?.msg).filter(Boolean).join(' ')
          : `Request failed (${res.status})`;
    throw new ApiError(res.status, msg);
  }
  return data as T;
}

// ---- shared row shapes (mirror bargain-api's pydantic responses) ----------

export interface Deal {
  id: string;
  asin: string;
  title: string;
  image_url: string | null;
  buy_url: string | null;
  buy_price: number;
  sell_price: number;
  sell_platform: string | null;
  historical_avg: number | null;
  discrepancy: number | null;
  deal_tier: string;
  retailer: string | null;
  deal_source: string | null;
  net_profit: number | null;
  roi: number | null;
  total_costs: number | null;
  platform_fee: number | null;
  bsr: number | null;
  category: string | null;
  niche: string | null;
  is_profitable: boolean;
  status: string;
  detected_at: string;
  best_coupon: {
    code?: string;
    discount_type?: string;
    discount_value?: number;
    effective_price?: number;
    savings?: number;
  } | null;
}

export interface RetailerCount {
  retailer: string;
  deals: number;
}

export interface WatchlistItem {
  id: string;
  item_name: string;
  target_price: number | null;
  current_price: number | null;
  retailers: { url: string; price: number | null }[];
  created_at: string | null;
}

export interface Niche {
  key: string;
  name: string;
  emoji: string;
  description: string;
  typical_margin: string;
}

// ---- deals feed (public) ---------------------------------------------------

export async function fetchDeals(
  opts: { retailer?: string; source?: string; niche?: string; limit?: number; offset?: number } = {},
  token?: string | null,
): Promise<Deal[]> {
  const qs = new URLSearchParams();
  if (opts.retailer) qs.set('retailer', opts.retailer);
  if (opts.source) qs.set('source', opts.source);
  if (opts.niche) qs.set('niche', opts.niche);
  qs.set('limit', String(opts.limit ?? 40));
  if (opts.offset) qs.set('offset', String(opts.offset));
  const path = token
    ? `/api/v1/arbitrage/deals?${qs.toString()}`
    : `/api/v1/arbitrage/deals/public?${qs.toString()}`;
  return api<Deal[]>(path, { method: 'GET', token: token ?? undefined });
}

export async function fetchRetailers(): Promise<RetailerCount[]> {
  return api<RetailerCount[]>('/api/v1/arbitrage/deals/public-retailers', { method: 'GET' });
}

export async function fetchDeal(id: string, token?: string | null): Promise<Deal> {
  const path = token ? `/api/v1/arbitrage/deals/${id}` : `/api/v1/arbitrage/deals/public/${id}`;
  return api<Deal>(path, { method: 'GET', token: token ?? undefined });
}

/**
 * Click-out — same flow as the site's deal cards. Returns the URL with the
 * affiliate tag attached; the click is logged server-side. Anonymous variant
 * works signed out (that's what the homepage uses).
 */
function withMobileClickUtm(url: string): string {
  if (!url || url.includes('utm_source=')) return url;
  const sep = url.includes('?') ? '&' : '?';
  return `${url}${sep}utm_source=bargainhuntrs&utm_medium=mobile_app&utm_campaign=deal_click`;
}

export async function trackClick(
  deal: Pick<Deal, 'id' | 'buy_url' | 'retailer' | 'asin' | 'title'>,
  token?: string | null,
): Promise<string> {
  const path = token ? '/api/v1/affiliate/click' : '/api/v1/affiliate/click/public';
  const clickUrl = withMobileClickUtm(deal.buy_url || '');
  const res = await api<{ affiliate_url: string }>(path, {
    token: token ?? undefined,
    body: {
      url: clickUrl,
      retailer: deal.retailer || '',
      asin: deal.asin || '',
      deal_id: deal.id,
      title: deal.title || '',
    },
  });
  return res.affiliate_url || clickUrl;
}

// ---- watchlist (authed) ----------------------------------------------------

export async function listWatchlist(token: string): Promise<WatchlistItem[]> {
  return api<WatchlistItem[]>('/api/v1/watchlist', { method: 'GET', token });
}

export async function addWatchlistItem(
  token: string,
  body: { item_name: string; retailer_url: string; target_price?: number },
): Promise<WatchlistItem> {
  return api<WatchlistItem>('/api/v1/watchlist', { token, body });
}

export async function refreshWatchlistItem(token: string, id: string): Promise<any> {
  return api(`/api/v1/watchlist/${id}/refresh`, { token, body: {} });
}

export async function deleteWatchlistItem(token: string, id: string): Promise<void> {
  await api(`/api/v1/watchlist/${id}`, { method: 'DELETE', token });
}

// ---- alert inbox (authed) ---------------------------------------------------

export interface UserAlert {
  id: string;
  type: string;
  title: string;
  description: string | null;
  source_url: string | null;
  potential_profit: number | null;
  status: string;
  is_read: boolean;
  read_at: string | null;
  sent_at: string | null;
  created_at: string;
}

export async function listAlerts(token: string): Promise<UserAlert[]> {
  return api<UserAlert[]>('/api/v1/alerts?limit=80', { method: 'GET', token });
}

export async function markAlertRead(token: string, id: string): Promise<UserAlert> {
  return api<UserAlert>(`/api/v1/alerts/${id}/read`, { method: 'PATCH', token });
}

export async function deleteAlert(token: string, id: string): Promise<void> {
  await api(`/api/v1/alerts/${id}`, { method: 'DELETE', token });
}

// ---- referrals (authed) -----------------------------------------------------

export interface ReferralStats {
  success: boolean;
  referral_code: string;
  referral_link: string;
  referral_count: number;
  total_aura_earned: number;
  has_claimed_referral: boolean;
}

export async function fetchReferralStats(token: string): Promise<ReferralStats> {
  return api<ReferralStats>('/api/v1/referrals/me', { method: 'GET', token });
}

export async function claimReferral(token: string, referralCode: string): Promise<{
  success: boolean;
  referee_aura_bonus: number;
}> {
  return api('/api/v1/referrals/claim', {
    token,
    body: { referral_code: referralCode.trim().toUpperCase() },
  });
}

// ---- SI deal verdict (authed) -----------------------------------------------

export interface AiStatus {
  configured: boolean;
  model: string | null;
}

export interface AiDealVerdict {
  source: 'ai' | 'rules';
  deal_id: string;
  verdict: 'buy' | 'wait' | 'monitor' | 'skip';
  confidence: number;
  summary: string;
  fair_price: string;
  resale_margin: string;
  risks: string[];
}

export async function fetchAiStatus(): Promise<AiStatus> {
  try {
    return await api<AiStatus>('/api/v1/ai/status', { method: 'GET' });
  } catch {
    return { configured: false, model: null };
  }
}

export async function fetchAiDealVerdict(token: string, dealId: string): Promise<AiDealVerdict> {
  return api<AiDealVerdict>(`/api/v1/ai/deal-verdict/${dealId}`, { method: 'GET', token });
}

// ---- profile (authed) ------------------------------------------------------

export interface MeProfile {
  id: string;
  email: string;
  firstName: string;
  lastName: string;
  nickname: string | null;
  role: string;
  subscriptionTier: string;
  subscribedNiches: string[];
  phoneNumber: string | null;
  emailVerified: boolean;
  phoneVerified: boolean;
}

export async function fetchMe(token: string): Promise<MeProfile> {
  return api<MeProfile>('/api/v1/auth/me', { method: 'GET', token });
}

export async function updateMe(
  token: string,
  body: { firstName?: string; lastName?: string; nickname?: string | null },
): Promise<any> {
  return api('/api/v1/auth/me', { method: 'PUT', token, body });
}

/**
 * Self-service account deletion (Play/Apple store requirement) — same
 * anonymize endpoint the site's /delete-account page calls. Tombstones
 * the user row, purges personal data, revokes every session. 2xx = gone —
 * the caller must then clear the local session.
 */
export async function deleteMe(token: string): Promise<any> {
  return api('/api/v1/auth/me', { method: 'DELETE', token });
}

export async function fetchNiches(
  token: string,
): Promise<{ subscribed_niches: string[]; available_niches: Niche[] }> {
  return api('/api/v1/auth/me/niches', { method: 'GET', token });
}

export async function updateNiches(token: string, keys: string[]): Promise<any> {
  return api('/api/v1/auth/me/niches', { method: 'PUT', token, body: { subscribed_niches: keys } });
}
