/**
 * eBay Partner Network rover-link wrapping — the ONLY place EPN IDs live.
 * Rebuilds any eBay item URL onto ebay.com with passive click tracking.
 * No redirects, interstitials, or UX distortion — the href itself is tracked.
 */
const EPN = {
  mkcid: "1",
  mkrid: "711-53200-19255-0",
  siteid: "0",
  campid: "5339286971",
  toolid: "20014",
  mkevt: "1",
} as const;

export function epnRoverUrl(raw: string | null | undefined): string {
  if (!raw) return "#";
  try {
    const u = new URL(raw, "https://www.ebay.com");
    if (!/(^|\.)ebay\.com$/i.test(u.hostname)) return raw;
    const params = new URLSearchParams({
      mkcid: EPN.mkcid,
      mkrid: EPN.mkrid,
      siteid: EPN.siteid,
      campid: EPN.campid,
      toolid: EPN.toolid,
      mkevt: EPN.mkevt,
    });
    return `https://www.ebay.com${u.pathname}?${params.toString()}`;
  } catch {
    return raw;
  }
}
