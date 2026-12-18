// SI Verdict — mobile counterpart of bargain-web's AiVerdict card. Hidden
// when the API is unconfigured; guests are routed through login because the
// endpoint is authenticated and rate-limited per user.

import React, { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { fetchAiDealVerdict, fetchAiStatus, type AiDealVerdict as Verdict } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { colors } from '../theme/colors';

const LABELS: Record<Verdict['verdict'], { label: string; color: string; bg: string }> = {
  buy: { label: 'POTENTIAL', color: colors.success, bg: colors.successTint },
  wait: { label: 'VERIFY / WAIT', color: colors.warning, bg: colors.warningTint },
  monitor: { label: 'MONITOR', color: colors.brandLight, bg: colors.brandTint },
  skip: { label: 'CAUTION', color: colors.danger, bg: colors.dangerTint },
};

export function AiVerdict({ dealId }: { dealId: string }) {
  const router = useRouter();
  const { token, freshToken } = useAuth();
  const [available, setAvailable] = useState<boolean | null>(null);
  const [verdict, setVerdict] = useState<Verdict | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    fetchAiStatus().then((s) => {
      if (!cancelled) setAvailable(!!s.configured);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  if (available !== true) return null;

  const load = async () => {
    if (loading || verdict) return;
    if (!token) {
      router.push('/login');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const fresh = await freshToken();
      if (!fresh) throw new Error('Sign in again to use SI Verdict.');
      setVerdict(await fetchAiDealVerdict(fresh, dealId));
    } catch (e: any) {
      setError(e?.message || 'SI verdict unavailable right now.');
    } finally {
      setLoading(false);
    }
  };

  if (!verdict) {
    return (
      <View style={styles.wrap}>
        <Pressable onPress={load} disabled={loading} style={({ pressed }) => [styles.button, (pressed || loading) && { opacity: 0.7 }]}>
          <Ionicons name="sparkles-outline" size={15} color={colors.brandLight} />
          <Text style={styles.buttonText}>{loading ? 'Analyzing…' : 'Get SI Verdict'}</Text>
        </Pressable>
        {error ? <Text style={styles.error}>{error}</Text> : null}
      </View>
    );
  }

  const style = LABELS[verdict.verdict] || LABELS.monitor;
  return (
    <View style={styles.card}>
      <View style={styles.cardHeader}>
        <View style={[styles.badge, { backgroundColor: style.bg }]}>
          <Text style={[styles.badgeText, { color: style.color }]}>{style.label}</Text>
        </View>
        <Text style={styles.confidence}>
          {verdict.confidence}% model confidence{verdict.source === 'rules' ? ' · quick analysis' : ''}
        </Text>
      </View>

      <Text style={styles.summary}>{verdict.summary}</Text>
      {verdict.fair_price ? (
        <Text style={styles.detail}><Text style={styles.detailLabel}>Reference-price context: </Text>{verdict.fair_price}</Text>
      ) : null}
      {verdict.resale_margin ? (
        <Text style={styles.detail}><Text style={styles.detailLabel}>Resale margin estimate: </Text>{verdict.resale_margin}</Text>
      ) : null}
      {verdict.risks?.length ? (
        <View style={styles.risks}>
          {verdict.risks.map((risk, index) => (
            <Text key={`${index}-${risk}`} style={styles.risk}>⚠ {risk}</Text>
          ))}
        </View>
      ) : null}
      <Text style={styles.disclaimer}>
        Screening estimate only — not shopping, resale, or investment advice. Confirm the live merchant price, seller, fees, demand, shipping, and return terms before spending money.
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { marginTop: 14, alignItems: 'flex-start' },
  button: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 7,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    backgroundColor: colors.brandTint,
    borderRadius: 11,
    paddingHorizontal: 13,
    paddingVertical: 9,
  },
  buttonText: { color: colors.brandLight, fontSize: 13, fontWeight: '800' },
  error: { color: colors.danger, fontSize: 12, marginTop: 8 },
  card: {
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 16,
    padding: 14,
    marginTop: 14,
  },
  cardHeader: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 8 },
  badge: { borderRadius: 7, paddingHorizontal: 7, paddingVertical: 3 },
  badgeText: { fontSize: 10, fontWeight: '900', letterSpacing: 0.4 },
  confidence: { color: colors.faint, fontSize: 11 },
  summary: { color: colors.text, fontSize: 13, lineHeight: 19, marginTop: 10 },
  detail: { color: colors.muted, fontSize: 12, lineHeight: 18, marginTop: 6 },
  detailLabel: { color: colors.text, fontWeight: '700' },
  risks: { marginTop: 7, gap: 3 },
  risk: { color: colors.warning, fontSize: 12, lineHeight: 17 },
  disclaimer: {
    color: colors.faint,
    fontSize: 10.5,
    lineHeight: 15,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    paddingTop: 8,
    marginTop: 10,
  },
});
