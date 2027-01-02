// TikTok Shop card grammar (owner directive 2027-01-02): clean media on top,
// commerce body BELOW the image — never overlaid. badge strip on the image's
// bottom edge carries the deal tier; the body carries title, the big price
// row with strikethrough + pct-off, and the retailer/freshness whisper.
// Every element is real data — no ratings/sold-count rows because we don't
// have them, and fake social proof is worse than none.

import React from 'react';
import { Image, Pressable, StyleSheet, Text, View } from 'react-native';
import type { Deal } from '../services/api';
import { hapticTap } from '../services/haptics';
import { pctOff, retailerLabel, usd } from '../lib/format';
import { colors } from '../theme/colors';

/* squarer than the video-native aspects — tiktok shop product media sits
 * near-square. mild variance keeps the masonry alive without tall-giraffe tiles. */
const ASPECTS = [1, 4 / 5, 1, 5 / 6, 4 / 5, 1];
export function aspectFor(id: string): number {
  let h = 0;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0;
  return ASPECTS[h % ASPECTS.length];
}

/* body height is constant — title is capped at 2 lines, price row and whisper
 * always render. the masonry balancer needs the real number, so export it. */
export const BODY_H = 88;
export function heightFor(deal: Deal, width: number): number {
  return width / aspectFor(deal.id) + BODY_H;
}

function tierStrip(tier: string | null | undefined): string | null {
  if (!tier) return null;
  const t = tier.replace(/_/g, ' ').toLowerCase();
  if (t === 'clearance') return 'clearance deal';
  if (t === 'flash') return 'flash deal';
  if (t === 'open box') return 'open box deal';
  return t;
}

function freshness(iso: string): string {
  const hours = (Date.now() - new Date(iso).getTime()) / 3600000;
  if (hours < 1) return 'just now';
  if (hours < 24) return `${Math.floor(hours)}h ago`;
  const days = Math.floor(hours / 24);
  return days === 1 ? '1d ago' : `${days}d ago`;
}

export function DealTile({ deal, width, onPress }: { deal: Deal; width: number; onPress: () => void }) {
  const off = pctOff(deal.historical_avg, deal.buy_price);
  const imgH = width / aspectFor(deal.id);
  const strip = tierStrip(deal.deal_tier);
  return (
    <Pressable
      onPress={() => {
        hapticTap();
        onPress();
      }}
      style={({ pressed }) => [{ width }, styles.tile, pressed && { opacity: 0.85 }]}
    >
      {/* clean media — nothing overlaid except the tier strip on the bottom edge */}
      <View style={{ width, height: imgH }}>
        {deal.image_url ? (
          <Image source={{ uri: deal.image_url }} style={StyleSheet.absoluteFill} resizeMode="cover" />
        ) : (
          <View style={[StyleSheet.absoluteFill, styles.noImage]} />
        )}
        {strip && (
          <View style={styles.strip}>
            <Text style={styles.stripText}>{strip}</Text>
          </View>
        )}
      </View>

      {/* commerce body — the tiktok shop anatomy, honest data only */}
      <View style={styles.body}>
        <Text style={styles.title} numberOfLines={2}>
          {deal.title}
        </Text>
        <View style={styles.priceRow}>
          <Text style={styles.price}>{usd(deal.buy_price)}</Text>
          {deal.historical_avg && deal.historical_avg > deal.buy_price ? (
            <Text style={styles.was}>{usd(deal.historical_avg)}</Text>
          ) : null}
          {off !== null && <Text style={styles.off}>-{off}%</Text>}
        </View>
        <View style={styles.whisperRow}>
          <Text style={styles.retailer}>{retailerLabel(deal.retailer)}</Text>
          <Text style={styles.fresh}>{freshness(deal.detected_at)}</Text>
        </View>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  tile: {
    borderRadius: 8,
    overflow: 'hidden',
    backgroundColor: colors.card,
    marginBottom: 6,
  },
  noImage: { backgroundColor: colors.cardSoft },
  strip: {
    position: 'absolute',
    left: 0,
    bottom: 0,
    backgroundColor: colors.brand,
    borderTopRightRadius: 6,
    paddingHorizontal: 7,
    paddingVertical: 3,
  },
  stripText: { color: colors.brandInk, fontSize: 10, fontWeight: '800' },
  body: {
    height: BODY_H,
    paddingHorizontal: 8,
    paddingTop: 6,
    gap: 3,
  },
  title: { color: colors.text, fontSize: 11.5, fontWeight: '600', lineHeight: 14.5 },
  priceRow: { flexDirection: 'row', alignItems: 'baseline', gap: 5, marginTop: 2 },
  price: { color: colors.brand, fontSize: 16, fontWeight: '800' },
  was: { color: colors.muted, fontSize: 11, textDecorationLine: 'line-through' },
  off: { color: '#f0606e', fontSize: 11.5, fontWeight: '800' },
  whisperRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: 1 },
  retailer: { color: colors.muted, fontSize: 10, fontWeight: '600' },
  fresh: { color: colors.muted, fontSize: 10 },
});
