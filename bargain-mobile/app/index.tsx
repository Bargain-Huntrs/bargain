// Boot router — decides the first real screen once auth state is known:
//   never launched → /onboarding (first-launch slides → login)
//   signed out     → /login     (guest browse offered from there)
//   signed in      → /(tabs)
// The native splash covers this; the brand mark below is the fallback while
// the redirect resolves.

import React, { useEffect } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useRouter } from 'expo-router';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Ionicons } from '@expo/vector-icons';
import { useAuth } from '../contexts/AuthContext';
import { ONBOARD_KEY } from '../services/auth';
import { BrandMark, Btn } from '../components/ui';
import { colors } from '../theme/colors';

export default function Boot() {
  const { status, bioLocked, unlock, signOut } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === 'restoring' || bioLocked) return;
    let cancelled = false;
    let routed = false;
    const go = (path: '/onboarding' | '/(tabs)' | '/login') => {
      if (!cancelled && !routed) {
        routed = true;
        router.replace(path);
      }
    };
    // Watchdog — if the onboarding-flag read never settles (wedged
    // AsyncStorage), force a route rather than sitting on the brand mark.
    // Onboarding is the safe default for guests (Skip → login in one tap).
    const timer = setTimeout(() => {
      go(status === 'authed' ? '/(tabs)' : '/onboarding');
    }, 4000);
    (async () => {
      const seen = await AsyncStorage.getItem(ONBOARD_KEY).catch(() => null);
      clearTimeout(timer);
      if (!seen) go('/onboarding');
      else if (status === 'authed') go('/(tabs)');
      else go('/login');
    })();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [status, bioLocked, router]);

  // Session restored, biometric gate on — hold here until it passes or the
  // user signs out. Guests (browse-without-account) never reach this.
  if (status === 'authed' && bioLocked) {
    return (
      <View style={styles.root}>
        <BrandMark size={72} />
        <Text style={styles.word}>BargainHuntrs</Text>
        <Ionicons name="lock-closed" size={22} color={colors.faint} style={{ marginTop: 18 }} />
        <View style={styles.unlock}>
          <Btn title="Unlock" onPress={unlock} small />
        </View>
        <Pressable onPress={signOut} hitSlop={10} style={{ marginTop: 20 }}>
          <Text style={styles.signout}>Sign out and use a different account</Text>
        </Pressable>
      </View>
    );
  }

  return (
    <View style={styles.root}>
      <BrandMark size={72} />
      <Text style={styles.word}>BargainHuntrs</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    backgroundColor: colors.bg,
    alignItems: 'center',
    justifyContent: 'center',
  },
  word: { color: colors.text, fontSize: 22, fontWeight: '800', marginTop: 14 },
  unlock: { marginTop: 18 },
  signout: { color: colors.brandLight, fontSize: 14, fontWeight: '600' },
});
