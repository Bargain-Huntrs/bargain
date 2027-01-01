// Shop now — explore-format deal discovery, same grammar as the web feed
// (owner directive 2027-01-01): horizontal category pills on top, masonry
// media grid below. Data plane unchanged: GET /api/v1/arbitrage/deals/public.
// Imageless deals never render — same structural ban as the web.

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  useWindowDimensions,
  View,
} from 'react-native';
import { useRouter } from 'expo-router';
import { fetchDeals, fetchRetailers, type Deal } from '../../services/api';
import { cacheRead, cacheWrite, staleLabel } from '../../services/cache';
import { hapticTap } from '../../services/haptics';
import { useAuth } from '../../contexts/AuthContext';
import { DealTile, aspectFor } from '../../components/DealTile';
import { Btn, Empty, Screen } from '../../components/ui';
import { retailerLabel } from '../../lib/format';
import { colors } from '../../theme/colors';

const SOURCES = [
  { key: '', label: 'All' },
  { key: 'online', label: 'Online' },
  { key: 'in_store', label: 'In-store' },
  { key: 'nearby', label: 'Nearby' },
] as const;

const PAGE = 40;

/* retailer feeds hand us breadcrumb paths — leaf is the category, path is
 * noise, nav artifacts are never the category. same normalization as the web
 * so pills and tiles can never disagree. */
function cleanCategory(raw: string): string {
  const segs = (raw || '')
    .split(/[>/|]/)
    .map((s) => s.trim().toLowerCase())
    .filter(Boolean)
    .filter((s) => !/^shop\s+(by|all|for)\b/.test(s) && s !== 'all');
  if (!segs.length) return '';
  return segs[segs.length - 1].replace(/^all\s+/, '');
}

export default function Feed() {
  const router = useRouter();
  const { status, freshToken } = useAuth();
  const { width: winWidth } = useWindowDimensions();
  const [retailer, setRetailer] = useState('');
  const [source, setSource] = useState('');
  const [pill, setPill] = useState('all');
  const [retailers, setRetailers] = useState<{ retailer: string; deals: number }[]>([]);
  const [rows, setRows] = useState<Deal[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [exhausted, setExhausted] = useState(false);
  const [error, setError] = useState('');
  const [staleAt, setStaleAt] = useState<number | null>(null);
  const loadingRef = useRef(false);

  const load = useCallback(
    async (isRefresh = false) => {
      if (isRefresh) setRefreshing(true);
      else setLoading(true);
      setError('');
      const key = `deals.${retailer || 'all'}.${source || 'all'}`;
      try {
        const token = status === 'authed' ? await freshToken() : null;
        const deals = await fetchDeals({
          retailer: retailer || undefined,
          source: source || undefined,
          limit: PAGE,
        }, token);
        setRows(deals);
        setExhausted(deals.length < PAGE);
        setStaleAt(null);
        cacheWrite(key, deals);
      } catch (e: any) {
        // Offline fallback — serve the last snapshot of this slice and say
        // how old it is, rather than a dead error screen.
        const cached = await cacheRead<Deal[]>(key);
        if (cached) {
          setRows(cached.data);
          setStaleAt(cached.at);
        } else {
          setError(e?.message || 'Could not load deals.');
        }
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [retailer, source, status, freshToken],
  );

  useEffect(() => {
    setPill('all');
    load();
  }, [load]);

  /* infinite scroll — same offset pagination the API already supports */
  const loadMore = useCallback(async () => {
    if (loadingRef.current || exhausted || loading || refreshing || rows.length === 0) return;
    loadingRef.current = true;
    setLoadingMore(true);
    try {
      const token = status === 'authed' ? await freshToken() : null;
      const more = await fetchDeals({
        retailer: retailer || undefined,
        source: source || undefined,
        limit: PAGE,
        offset: rows.length,
      }, token);
      if (more.length < PAGE) setExhausted(true);
      if (more.length) {
        setRows((prev) => {
          const seen = new Set(prev.map((d) => d.id));
          return [...prev, ...more.filter((d) => !seen.has(d.id))];
        });
      }
    } catch {
      // silent — the user can keep scrolling the rows they already have
    } finally {
      loadingRef.current = false;
      setLoadingMore(false);
    }
  }, [exhausted, loading, refreshing, rows.length, retailer, source, status, freshToken]);

  // Retailer chips — top stores by live deal count (public endpoint). The
  // last list is cached too so filters still render offline.
  useEffect(() => {
    fetchRetailers()
      .then((rs) => {
        setRetailers(rs.slice(0, 10));
        cacheWrite('retailers', rs.slice(0, 10));
      })
      .catch(async () => {
        const cached = await cacheRead<{ retailer: string; deals: number }[]>('retailers');
        if (cached) setRetailers(cached.data);
      });
  }, []);

  /* the grid never renders imageless rows — same structural ban as the web */
  const imaged = useMemo(() => rows.filter((d) => !!d.image_url), [rows]);

  const pills = useMemo(() => {
    const counts = new Map<string, number>();
    for (const d of imaged) {
      const c = cleanCategory(d.category || d.niche || '');
      if (c) counts.set(c, (counts.get(c) || 0) + 1);
    }
    return [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 14);
  }, [imaged]);

  const visible = useMemo(() => {
    if (pill === 'all') return imaged;
    return imaged.filter((d) => cleanCategory(d.category || d.niche || '') === pill);
  }, [imaged, pill]);

  /* two-column masonry — round-robin with per-tile aspect variance. column
   * width derives from the window so rotation/tablet stay correct. */
  const colWidth = (winWidth - 8 - 4) / 2; // 4px side gutters, 4px center gutter
  const columns = useMemo(() => {
    const left: Deal[] = [];
    const right: Deal[] = [];
    const heights = [0, 0];
    for (const d of visible) {
      const h = colWidth / aspectFor(d.id);
      if (heights[0] <= heights[1]) {
        left.push(d);
        heights[0] += h;
      } else {
        right.push(d);
        heights[1] += h;
      }
    }
    return [left, right] as const;
  }, [visible, colWidth]);

  const header = (
    <View>
      <View style={styles.headerRow}>
        <Text style={styles.wordmark}>shop now</Text>
        <Text style={styles.headerSub}>live deals</Text>
      </View>

      {/* category pill bar — the explore grammar's primary navigation */}
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        contentContainerStyle={styles.chips}
      >
        <Pressable
          onPress={() => {
            hapticTap();
            setPill('all');
          }}
          style={[styles.chip, pill === 'all' && styles.chipOn]}
        >
          <Text style={[styles.chipText, pill === 'all' && styles.chipTextOn]}>all</Text>
        </Pressable>
        {pills.map(([cat, count]) => {
          const on = pill === cat;
          return (
            <Pressable
              key={cat}
              onPress={() => {
                hapticTap();
                setPill(on ? 'all' : cat);
              }}
              style={[styles.chip, on && styles.chipOn]}
            >
              <Text style={[styles.chipText, on && styles.chipTextOn]}>
                {cat} · {count}
              </Text>
            </Pressable>
          );
        })}
      </ScrollView>

      {/* store + source filters — secondary row, same pill grammar */}
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        contentContainerStyle={[styles.chips, { paddingTop: 0 }]}
      >
        {SOURCES.map((s) => {
          const on = source === s.key;
          return (
            <Pressable
              key={s.key}
              onPress={() => {
                hapticTap();
                setSource(s.key);
              }}
              style={[styles.chip, styles.chipStore, on && styles.chipOn]}
            >
              <Text style={[styles.chipText, on && styles.chipTextOn]}>{s.label}</Text>
            </Pressable>
          );
        })}
        <Pressable
          onPress={() => {
            hapticTap();
            setRetailer('');
          }}
          style={[styles.chip, styles.chipStore, retailer === '' && styles.chipOn]}
        >
          <Text style={[styles.chipText, retailer === '' && styles.chipTextOn]}>All stores</Text>
        </Pressable>
        {retailers.map((r) => {
          const on = retailer === r.retailer;
          return (
            <Pressable
              key={r.retailer}
              onPress={() => {
                hapticTap();
                setRetailer(on ? '' : r.retailer);
              }}
              style={[styles.chip, styles.chipStore, on && styles.chipOn]}
            >
              <Text style={[styles.chipText, on && styles.chipTextOn]}>
                {retailerLabel(r.retailer)} · {r.deals}
              </Text>
            </Pressable>
          );
        })}
      </ScrollView>

      {staleAt ? (
        <Text style={styles.staleNote}>
          Offline — showing deals from {staleLabel(staleAt)}. Pull to refresh.
        </Text>
      ) : null}
    </View>
  );

  if (loading) {
    return (
      <Screen>
        <View style={styles.center}>
          <ActivityIndicator size="large" color={colors.brandLight} />
        </View>
      </Screen>
    );
  }

  if (error) {
    return (
      <Screen>
        {header}
        <View style={styles.center}>
          <Text style={styles.errText}>{error}</Text>
          <Btn title="Retry" onPress={() => load()} small />
        </View>
      </Screen>
    );
  }

  return (
    <Screen>
      <ScrollView
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={() => load(true)}
            tintColor={colors.brandLight}
            colors={[colors.brandLight]}
            progressBackgroundColor={colors.card}
          />
        }
        onScroll={({ nativeEvent }) => {
          const { contentOffset, contentSize, layoutMeasurement } = nativeEvent;
          if (contentOffset.y + layoutMeasurement.height > contentSize.height - 600) loadMore();
        }}
        scrollEventThrottle={200}
        contentContainerStyle={{ paddingBottom: 24 }}
      >
        {header}
        {visible.length === 0 ? (
          <Empty
            title="nothing in this category yet"
            sub="the scanner adds deals all day — pull to refresh or widen the filters."
          />
        ) : (
          <View style={styles.grid}>
            {[0, 1].map((col) => (
              <View key={col} style={styles.col}>
                {columns[col].map((d) => (
                  <DealTile
                    key={d.id}
                    deal={d}
                    width={colWidth}
                    onPress={() => router.push(`/deal/${d.id}`)}
                  />
                ))}
              </View>
            ))}
          </View>
        )}
        {loadingMore ? (
          <ActivityIndicator style={{ marginVertical: 16 }} color={colors.brandLight} />
        ) : null}
      </ScrollView>
    </Screen>
  );
}

const styles = StyleSheet.create({
  headerRow: {
    flexDirection: 'row',
    alignItems: 'baseline',
    justifyContent: 'space-between',
    paddingHorizontal: 12,
    paddingTop: 8,
    paddingBottom: 10,
  },
  wordmark: { color: colors.text, fontSize: 20, fontWeight: '800' },
  headerSub: { color: colors.muted, fontSize: 12, fontWeight: '600' },
  chips: { paddingHorizontal: 12, gap: 8, paddingBottom: 10, paddingTop: 2 },
  chip: {
    borderRadius: 999,
    paddingHorizontal: 13,
    paddingVertical: 6,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
  },
  chipStore: { paddingVertical: 5 },
  chipOn: { backgroundColor: colors.brandTint, borderColor: 'rgba(52,211,153,0.5)' },
  chipText: { color: colors.muted, fontSize: 12.5, fontWeight: '600' },
  chipTextOn: { color: colors.brandLight },
  grid: { flexDirection: 'row', paddingHorizontal: 4, gap: 4 },
  col: { flex: 1 },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  errText: { color: colors.muted, fontSize: 14, textAlign: 'center', marginBottom: 16 },
  staleNote: {
    color: colors.faint,
    fontSize: 11,
    textAlign: 'center',
    paddingBottom: 10,
    paddingHorizontal: 16,
  },
});
