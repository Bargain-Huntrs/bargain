import type { MetadataRoute } from "next";

// Replaces the old Cloudflare Pages Function (functions/sitemap.xml.ts) which
// returned 404 under the OpenNext Workers deployment. Fetches active deals
// from the public API at request time, paginating 200 at a time.

import { retailerSlug } from "@/lib/retailers";
import { DEAL_CATEGORIES } from "@/lib/deal-categories";
import { MERCHANT_SLUGS } from "@/lib/merchants";

const BASE_URL = "https://www.bargainhuntrs.com";
// Server-side fetches must use the api-guard upstream, not api.bargainhuntrs.com:
// the zone rate-limit rule 429s worker-egress IPs before api-guard is invoked.
// bargain-api.settleinpeace.com is the same tunnel origin api-guard proxies to.
const API_URL =
  process.env.API_INTERNAL_URL || "https://bargain-api.settleinpeace.com";
const MAX_LIMIT = 200;

export const revalidate = 3600;

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const now = new Date().toISOString();

  const staticUrls: MetadataRoute.Sitemap = [
    { url: `${BASE_URL}/`, lastModified: now, changeFrequency: "hourly", priority: 1.0 },
    { url: `${BASE_URL}/deals`, lastModified: now, changeFrequency: "hourly", priority: 0.9 },
    { url: `${BASE_URL}/categories`, lastModified: now, changeFrequency: "weekly", priority: 0.7 },
    ...DEAL_CATEGORIES.map((c) => ({
      url: `${BASE_URL}/categories/${c.slug}`,
      lastModified: now,
      changeFrequency: "weekly" as const,
      priority: 0.8,
    })),
    { url: `${BASE_URL}/deals/best`, lastModified: now, changeFrequency: "daily", priority: 0.8 },
    { url: `${BASE_URL}/deals/today`, lastModified: now, changeFrequency: "hourly", priority: 0.9 },
    { url: `${BASE_URL}/deals/amazon-deals`, lastModified: now, changeFrequency: "hourly", priority: 0.8 },
    { url: `${BASE_URL}/deals/walmart-deals`, lastModified: now, changeFrequency: "hourly", priority: 0.8 },
    { url: `${BASE_URL}/deals/cyber-monday`, lastModified: now, changeFrequency: "hourly", priority: 0.9 },
    { url: `${BASE_URL}/deals/clearance`, lastModified: now, changeFrequency: "hourly", priority: 0.8 },
    { url: `${BASE_URL}/deals/price-drops`, lastModified: now, changeFrequency: "hourly", priority: 0.8 },
    { url: `${BASE_URL}/deals/over-50-off`, lastModified: now, changeFrequency: "hourly", priority: 0.8 },
    { url: `${BASE_URL}/deals/under-10`, lastModified: now, changeFrequency: "hourly", priority: 0.8 },
    { url: `${BASE_URL}/deals/trending`, lastModified: now, changeFrequency: "daily", priority: 0.7 },
    { url: `${BASE_URL}/deals/retailers`, lastModified: now, changeFrequency: "weekly", priority: 0.6 },
    { url: `${BASE_URL}/retailers`, lastModified: now, changeFrequency: "weekly", priority: 0.8 },
    { url: `${BASE_URL}/stores`, lastModified: now, changeFrequency: "daily", priority: 0.8 },
    { url: `${BASE_URL}/deals/calendar`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/community`, lastModified: now, changeFrequency: "daily", priority: 0.7 },
    { url: `${BASE_URL}/roadmap`, lastModified: now, changeFrequency: "daily", priority: 0.6 },
    { url: `${BASE_URL}/seller`, lastModified: now, changeFrequency: "weekly", priority: 0.6 },
    { url: `${BASE_URL}/pricing`, lastModified: now, changeFrequency: "monthly", priority: 0.5 },
    { url: `${BASE_URL}/contact`, lastModified: now, changeFrequency: "yearly", priority: 0.4 },
    { url: `${BASE_URL}/waitlist`, lastModified: now, changeFrequency: "weekly", priority: 0.6 },
    { url: `${BASE_URL}/coupons`, lastModified: now, changeFrequency: "daily", priority: 0.6 },
    { url: `${BASE_URL}/real-estate`, lastModified: now, changeFrequency: "weekly", priority: 0.8 },
    { url: `${BASE_URL}/real-estate/deals`, lastModified: now, changeFrequency: "daily", priority: 0.8 },
    { url: `${BASE_URL}/auctions`, lastModified: now, changeFrequency: "hourly", priority: 0.8 },
    { url: `${BASE_URL}/tools/profit-calculator`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/tools/real-estate-calculator`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/tools/listing-generator`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/guides`, lastModified: now, changeFrequency: "weekly", priority: 0.8 },
    { url: `${BASE_URL}/guides/how-to-find-price-glitches`, lastModified: now, changeFrequency: "monthly", priority: 0.8 },
    { url: `${BASE_URL}/guides/amazon-arbitrage-guide`, lastModified: now, changeFrequency: "monthly", priority: 0.8 },
    { url: `${BASE_URL}/guides/retail-arbitrage-for-beginners`, lastModified: now, changeFrequency: "monthly", priority: 0.8 },
    { url: `${BASE_URL}/guides/best-times-to-find-deals`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/guides/how-resellers-find-deep-discounts`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/guides/how-to-read-clearance-tags`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/guides/warehouse-club-arbitrage`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/guides/coupon-stacking-rules`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/guides/how-to-spot-fake-discounts`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/guides/online-arbitrage-vs-retail-arbitrage`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/guides/best-things-to-flip-for-profit`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/guides/how-to-check-store-inventory`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
    { url: `${BASE_URL}/referrals`, lastModified: now, changeFrequency: "monthly", priority: 0.5 },
    { url: `${BASE_URL}/about`, lastModified: now, changeFrequency: "monthly", priority: 0.6 },
    { url: `${BASE_URL}/privacy`, lastModified: now, changeFrequency: "yearly", priority: 0.2 },
    { url: `${BASE_URL}/terms`, lastModified: now, changeFrequency: "yearly", priority: 0.2 },
    { url: `${BASE_URL}/disclosure`, lastModified: now, changeFrequency: "yearly", priority: 0.4 },
    { url: `${BASE_URL}/dropship-terms`, lastModified: now, changeFrequency: "yearly", priority: 0.3 },
    { url: `${BASE_URL}/privacy-app`, lastModified: now, changeFrequency: "yearly", priority: 0.3 },
    { url: `${BASE_URL}/delete-account`, lastModified: now, changeFrequency: "yearly", priority: 0.3 },
  ];

  // All three API sections run in parallel — sequential 8s timeouts could
  // stretch a slow API into a ~30s sitemap render. Each fetch is bounded at
  // 5s and each section fails open to its own empty slice.
  const FETCH_INIT: RequestInit = {
    headers: { "User-Agent": "BargainHuntrs-Sitemap/1.0" },
    signal: AbortSignal.timeout(30000),
  };

  const loadDealUrls = async (): Promise<MetadataRoute.Sitemap> => {
    const urls: MetadataRoute.Sitemap = [];
    try {
      for (let offset = 0; offset < 2000; offset += MAX_LIMIT) {
        const res = await fetch(
          `${API_URL}/api/v1/arbitrage/deals/public?limit=${MAX_LIMIT}&offset=${offset}`,
          FETCH_INIT
        );
        if (!res.ok) break;
        const deals = await res.json();
        if (!Array.isArray(deals) || deals.length === 0) break;
        urls.push(
          ...deals.map(
            (deal: {
              id: string;
              detected_at?: string;
              updated_at?: string;
            }) => ({
              url: `${BASE_URL}/deals/${deal.id}`,
              lastModified: deal.detected_at || deal.updated_at || now,
              changeFrequency: "daily" as const,
              priority: 0.7,
            })
          )
        );
        if (deals.length < MAX_LIMIT) break;
      }
    } catch {
      // If the API is unreachable, return static pages only
    }
    return urls;
  };

  const loadStoreUrls = async (): Promise<MetadataRoute.Sitemap> => {
    try {
      const res = await fetch(
        `${API_URL}/api/v1/arbitrage/deals/public-retailers`,
        FETCH_INIT
      );
      if (!res.ok) return [];
      const retailers = await res.json();
      if (!Array.isArray(retailers)) return [];
      const live = retailers.map(
        (r: { retailer?: unknown }) => retailerSlug(String(r.retailer)),
      );
      // Curated merchants get pages whether or not the feed has live deals;
      // merge with the live-retailer slugs (deduped).
      const slugs = [...new Set([...MERCHANT_SLUGS, ...live])];
      return slugs.map((slug) => ({
        url: `${BASE_URL}/stores/${slug}`,
        lastModified: now,
        changeFrequency: "hourly" as const,
        priority: MERCHANT_SLUGS.includes(slug) ? 0.8 : 0.7,
      }));
    } catch {
      return [];
    }
  };

  const loadCouponUrls = async (): Promise<MetadataRoute.Sitemap> => {
    try {
      const res = await fetch(
        `${API_URL}/api/v1/coupons/public/retailers`,
        FETCH_INIT
      );
      if (!res.ok) return [];
      const retailers = await res.json();
      if (!Array.isArray(retailers)) return [];
      return retailers.map((r: unknown) => ({
        url: `${BASE_URL}/coupons/${retailerSlug(String(r))}`,
        lastModified: now,
        changeFrequency: "daily" as const,
        priority: 0.7,
      }));
    } catch {
      return [];
    }
  };

  const [dealUrls, storeUrls, couponUrls] = await Promise.all([
    loadDealUrls(),
    loadStoreUrls(),
    loadCouponUrls(),
  ]);

  return [...staticUrls, ...storeUrls, ...couponUrls, ...dealUrls];
}
