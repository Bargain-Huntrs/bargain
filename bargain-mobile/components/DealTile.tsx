// Explore-format masonry tile — the tiktok.com/explore grammar the web feed
// uses, ported to native: full-bleed media, discount badge top-left, price +
// retailer overlaid at the bottom. No card chrome, no corporate rows.

import React from 'react';
import { Image, Pressable, StyleSheet, Text, View } from 'react-native';
import type { Deal } from '../services/api';
import { hapticTap } from '../services/haptics';
import { pctOff, retailerLabel, usd } from '../lib/format';
import { colors } from '../theme/colors';

/* deterministic aspect variance — same rhythm as the web grid. tall-dominant
 * because the format is media-native even when the media is product photos. */
const ASPECTS = [3 / 4, 3 / 4, 4 / 5, 3 / 4, 1, 4 / 5];
export function aspectFor(id: string): number {
  let h = 0;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0;
  return ASPECTS[h % ASPECTS.length];
}

export function DealTile({ deal, width, onPress }: { deal: Deal; width: number; onPress: () => void }) {
  const off = pctOff(deal.historical_avg, deal.buy_price);
  const height = width / aspectFor(deal.id);
  return (
    <Pressable
      onPress={() => {
        hapticTap();
        onPress();
      }}
      style={({ pressed }) => [{ width, height }, styles.tile, pressed && { opacity: 0.85 }]}
    >
      {deal.image_url ? (
        <Image source={{ uri: deal.image_url }} style={StyleSheet.absoluteFill} resizeMode="cover" />
      ) : (
        <View style={[StyleSheet.absoluteFill, styles.noImage]} />
      )}

      {off !== null && (
        <View style={styles.offBadge}>
          <Text style={styles.offText}>-{off}%</Text>
        </View>
      )}

      {/* scrim + overlay — price is the headline, everything else whispers */}
      <View style={styles.scrim} pointerEvents="none" />
      <View style={styles.overlay} pointerEvents="none">
        <Text style={styles.title} numberOfLines={2}>
          {deal.title}
        </Text>
        <View style={styles.priceRow}>
          <Text style={styles.price}>{usd(deal.buy_price)}</Text>
          {deal.historical_avg && deal.historical_avg > deal.buy_price ? (
            <Text style={styles.was}>{usd(deal.historical_avg)}</Text>
          ) : null}
        </View>
        <Text style={styles.retailer}>{retailerLabel(deal.retailer)}</Text>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  tile: {
    borderRadius: 4,
    overflow: 'hidden',
    backgroundColor: colors.cardSoft,
    marginBottom: 4,
  },
  noImage: { backgroundColor: colors.card },
  offBadge: {
    position: 'absolute',
    top: 6,
    left: 6,
    backgroundColor: colors.brand,
    borderRadius: 5,
    paddingHorizontal: 5,
    paddingVertical: 2,
  },
  offText: { color: colors.brandInk, fontSize: 10, fontWeight: '800' },
  scrim: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    height: '45%',
    backgroundColor: 'rgba(9,9,11,0.55)',
    borderBottomLeftRadius: 4,
    borderBottomRightRadius: 4,
  },
  overlay: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    padding: 8,
    gap: 2,
  },
  title: { color: colors.text, fontSize: 11, fontWeight: '600', lineHeight: 14 },
  priceRow: { flexDirection: 'row', alignItems: 'baseline', gap: 6, marginTop: 2 },
  price: { color: colors.text, fontSize: 14, fontWeight: '800' },
  was: { color: colors.muted, fontSize: 10.5, textDecorationLine: 'line-through' },
  retailer: { color: colors.muted, fontSize: 10, fontWeight: '600', marginTop: 1 },
});
