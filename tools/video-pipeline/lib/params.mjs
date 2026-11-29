// params.mjs — Bargain snapshot -> ClipStakes engine template params.
// This is the Bargain-coupled mapping layer: it knows the public deal-feed
// shape and emits the generic params contract consumed by the engine's
// deal-of-the-day template. It produces params — never videos.

function shortTitle(t) {
  const clean = String(t || '').replace(/\s+/g, ' ').trim();
  const first = clean.split(/\s+[|–—-]\s+/)[0].split(',').slice(0, 2).join(',');
  const words = first.split(/\s+/).filter(Boolean);
  return (words.length > 9 ? words.slice(0, 9).join(' ') : first).slice(0, 58);
}

function detectedLabel(iso) {
  const ageH = Math.max(0, (Date.now() - new Date(iso).getTime()) / 36e5);
  if (ageH < 2) return 'just now';
  if (ageH < 24) return 'today';
  if (ageH < 72) return 'this week';
  return 'recently';
}

export function dealOfTheDayParams(snap, cfg) {
  const d = snap?.selectedDeal;
  if (!d) throw new Error('snapshot has no selectedDeal — no usable public deals harvested');
  return {
    template: 'deal-of-the-day',
    params: {
      title: d.title,
      shortTitle: shortTitle(d.title),
      retailer: d.retailer || 'online retailer',
      tier: d.deal_tier || 'deal',
      productImageUrl: d.image_url,
      wasPrice: d.was_price,
      dealPrice: d.buy_price,
      discountPercent: d.discount_percent,
      savingsAmount: d.savings_amount,
      detectedLabel: detectedLabel(d.detected_at),
      dealUrl: `${cfg.dealsApi.siteDealBase}/${d.id}`,
      buyUrl: d.buy_url,
      ctaSpoken: "See today's deal at bargain hunters dot com.",
      ctaSub: 'Check the live price',
      hashtags: ['#deals', '#pricedrop', '#clearance', '#bargainhunter', '#bargainhuntrs'],
      disclosure: 'Deals may earn us a commission',
    },
  };
}
