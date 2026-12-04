// Root layout — keeps the native splash up while the keychain session is
// restored, then mounts the router. Dark-only app; light status bar chrome.

import React, { useEffect } from 'react';
import { Stack, useRouter } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { NavigationBar } from 'expo-navigation-bar';
import * as SplashScreen from 'expo-splash-screen';
import { AuthProvider, useAuth } from '../contexts/AuthContext';
import { ErrorBoundary } from '../components/ErrorBoundary';
import { wireNotificationHandlers } from '../services/push';
import { colors } from '../theme/colors';

SplashScreen.preventAutoHideAsync().catch(() => {});

function RootStack() {
  const { status } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status !== 'restoring') {
      SplashScreen.hideAsync().catch(() => {});
    }
  }, [status]);

  // Absolute splash bound — the auth watchdog (contexts/AuthContext.tsx)
  // flips status within ~12s, but even if both fail the splash must not
  // hold the app hostage: the boot screen renders the brand mark behind it.
  useEffect(() => {
    const t = setTimeout(() => {
      SplashScreen.hideAsync().catch(() => {});
    }, 15000);
    return () => clearTimeout(t);
  }, []);

  // Foreground banners + notification-tap → deal deep link. No-op without
  // the native module (older OTA'd binaries).
  useEffect(() => {
    wireNotificationHandlers((path) => router.push(path as never));
  }, [router]);

  return (
    <>
      <StatusBar style="light" />
      <NavigationBar style="light" />
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: colors.bg },
        }}
      />
    </>
  );
}

export default function RootLayout() {
  return (
    <ErrorBoundary>
      <AuthProvider>
        <RootStack />
      </AuthProvider>
    </ErrorBoundary>
  );
}
