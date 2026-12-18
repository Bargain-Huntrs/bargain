// Alerts — the account alert inbox (bargain-api /api/v1/alerts). Watchlist
// target crossings and deal alerts land here even when email is delayed or
// disabled, so mobile/web expose the same durable notification state.

import React, { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Alert as NativeAlert,
  FlatList,
  Linking,
  Pressable,
  RefreshControl,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import {
  deleteAlert,
  listAlerts,
  markAlertRead,
  type UserAlert,
} from '../../services/api';
import { cacheRead, cacheWrite, staleLabel } from '../../services/cache';
import { hapticOk, hapticTap, hapticWarn } from '../../services/haptics';
import { useAuth } from '../../contexts/AuthContext';
import { Empty, Screen } from '../../components/ui';
import { ago, hostOf } from '../../lib/format';
import { colors } from '../../theme/colors';

export default function Alerts() {
  const router = useRouter();
  const { status, user, freshToken } = useAuth();
  const [rows, setRows] = useState<UserAlert[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [staleAt, setStaleAt] = useState<number | null>(null);
  const [busyId, setBusyId] = useState('');

  const load = useCallback(
    async (isRefresh = false) => {
      if (status !== 'authed') {
        setLoading(false);
        return;
      }
      if (isRefresh) setRefreshing(true);
      else setLoading(true);
      setError('');
      try {
        const t = await freshToken();
        if (!t) throw new Error('Session expired — sign in again.');
        const alerts = await listAlerts(t);
        setRows(alerts);
        setStaleAt(null);
        cacheWrite(`alerts.${user?.id ?? 'anon'}`, alerts);
      } catch (e: any) {
        const cached = await cacheRead<UserAlert[]>(`alerts.${user?.id ?? 'anon'}`);
        if (cached) {
          setRows(cached.data);
          setStaleAt(cached.at);
        } else {
          setError(e?.message || 'Could not load alerts.');
        }
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [status, user, freshToken],
  );

  useEffect(() => {
    load();
  }, [load]);

  const markRead = async (item: UserAlert) => {
    if (busyId || item.is_read) return;
    hapticTap();
    setBusyId(item.id);
    try {
      const t = await freshToken();
      if (!t) throw new Error('Session expired — sign in again.');
      await markAlertRead(t, item.id);
      hapticOk();
      setRows((prev) => {
        const next = prev.map((row) => (row.id === item.id ? { ...row, is_read: true } : row));
        cacheWrite(`alerts.${user?.id ?? 'anon'}`, next);
        return next;
      });
    } catch (e: any) {
      NativeAlert.alert('Could not update alert', e?.message || 'Try again later.');
    } finally {
      setBusyId('');
    }
  };

  const remove = (item: UserAlert) => {
    NativeAlert.alert('Remove alert?', 'This only removes the notification, not the watched item.', [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Remove',
        style: 'destructive',
        onPress: async () => {
          if (busyId) return;
          setBusyId(item.id);
          try {
            const t = await freshToken();
            if (!t) throw new Error('Session expired — sign in again.');
            await deleteAlert(t, item.id);
            hapticWarn();
            setRows((prev) => {
              const next = prev.filter((row) => row.id !== item.id);
              cacheWrite(`alerts.${user?.id ?? 'anon'}`, next);
              return next;
            });
          } catch (e: any) {
            NativeAlert.alert('Remove failed', e?.message || 'Try again later.');
          } finally {
            setBusyId('');
          }
        },
      },
    ]);
  };

  if (status === 'guest') {
    return (
      <Screen>
        <View style={styles.center}>
          <Empty
            title="Sign in for alerts"
            sub="Watchlist target crossings and deal alerts are saved to your account inbox."
            action={
              <Pressable style={styles.signInBtn} onPress={() => router.push('/login')}>
                <Text style={styles.signInText}>Sign in</Text>
              </Pressable>
            }
          />
        </View>
      </Screen>
    );
  }

  if (loading && rows.length === 0) {
    return (
      <Screen>
        <View style={styles.center}>
          <ActivityIndicator color={colors.brandLight} size="large" />
        </View>
      </Screen>
    );
  }

  return (
    <Screen>
      <View style={styles.headerRow}>
        <Text style={styles.wordmark}>Alerts</Text>
        <Text style={styles.count}>{rows.filter((row) => !row.is_read).length} new</Text>
      </View>
      <Text style={styles.sub}>Deal matches and watchlist target crossings — saved here even when email is delayed.</Text>
      {error ? <Text style={styles.errText}>{error}</Text> : null}
      {staleAt ? <Text style={styles.staleNote}>Offline copy from {staleLabel(staleAt)}</Text> : null}
      <FlatList
        data={rows}
        keyExtractor={(item) => item.id}
        renderItem={({ item }) => {
          const busy = busyId === item.id;
          return (
            <View style={[styles.row, !item.is_read && styles.rowUnread]}>
              <View style={styles.rowMain}>
                <View style={styles.titleRow}>
                  {!item.is_read ? <View style={styles.unreadDot} /> : null}
                  <Text style={styles.rowTitle} numberOfLines={2}>
                    {item.title}
                  </Text>
                </View>
                <Text style={styles.rowMeta}>
                  {item.type.replace(/_/g, ' ')} · {ago(item.created_at)}
                  {item.sent_at ? ' · emailed' : item.status === 'delayed' ? ' · email delayed' : ''}
                </Text>
                {item.description ? (
                  <Text style={styles.rowBody} numberOfLines={4}>
                    {item.description}
                  </Text>
                ) : null}
                {item.source_url ? <Text style={styles.rowHost}>{hostOf(item.source_url)}</Text> : null}
              </View>
              <View style={styles.rowActions}>
                {item.source_url ? (
                  <Pressable
                    onPress={() => {
                      hapticTap();
                      Linking.openURL(item.source_url as string).catch(() => {});
                    }}
                    hitSlop={10}
                    style={styles.rowBtn}
                  >
                    <Ionicons name="open-outline" size={18} color={colors.brandLight} />
                  </Pressable>
                ) : null}
                {!item.is_read ? (
                  <Pressable onPress={() => markRead(item)} hitSlop={10} style={styles.rowBtn} disabled={busy}>
                    <Ionicons name="checkmark" size={19} color={colors.success} />
                  </Pressable>
                ) : null}
                <Pressable onPress={() => remove(item)} hitSlop={10} style={styles.rowBtn} disabled={busy}>
                  <Ionicons name="trash-outline" size={17} color={colors.danger} />
                </Pressable>
              </View>
            </View>
          );
        }}
        ListEmptyComponent={
          <Empty
            title="No alerts yet"
            sub="When a watched item crosses your target price or a deal alert matches your account, it will appear here."
          />
        }
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={() => load(true)}
            tintColor={colors.brandLight}
            colors={[colors.brandLight]}
            progressBackgroundColor={colors.card}
          />
        }
        contentContainerStyle={{ paddingBottom: 24, flexGrow: 1 }}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'baseline',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingTop: 8,
  },
  wordmark: { color: colors.text, fontSize: 22, fontWeight: '800' },
  count: { color: colors.brandLight, fontSize: 12, fontWeight: '800' },
  sub: { color: colors.muted, fontSize: 12, paddingHorizontal: 16, paddingTop: 4, paddingBottom: 14 },
  signInBtn: { backgroundColor: colors.brand, borderRadius: 12, paddingHorizontal: 20, paddingVertical: 12 },
  signInText: { color: colors.brandInk, fontWeight: '800' },
  row: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 14,
    marginHorizontal: 16,
    marginBottom: 10,
    paddingHorizontal: 14,
    paddingVertical: 12,
    gap: 8,
  },
  rowUnread: { borderColor: 'rgba(52,211,153,0.45)' },
  rowMain: { flex: 1, minWidth: 0 },
  titleRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 7 },
  unreadDot: { width: 7, height: 7, borderRadius: 4, backgroundColor: colors.brandLight, marginTop: 5 },
  rowTitle: { color: colors.text, fontSize: 14, fontWeight: '700', flex: 1 },
  rowMeta: { color: colors.faint, fontSize: 11, marginTop: 3, textTransform: 'capitalize' },
  rowBody: { color: colors.muted, fontSize: 12, lineHeight: 17, marginTop: 7 },
  rowHost: { color: colors.brandLight, fontSize: 11, marginTop: 7, fontWeight: '700' },
  rowActions: { alignItems: 'center', gap: 8 },
  rowBtn: { padding: 5 },
  errText: { color: colors.danger, fontSize: 13, marginBottom: 10, paddingHorizontal: 16 },
  staleNote: {
    color: colors.faint,
    fontSize: 11,
    textAlign: 'center',
    paddingBottom: 10,
    paddingHorizontal: 16,
  },
});
