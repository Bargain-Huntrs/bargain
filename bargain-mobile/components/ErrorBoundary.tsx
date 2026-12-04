// Root error boundary — mounted in app/_layout.tsx around the entire tree.
// A render-time throw anywhere (providers, screens, native-module quirks)
// lands on this themed fallback instead of a white screen / silent kill.
// "Try again" resets the boundary and re-mounts the children; the error
// itself is logged, never shown raw to the user beyond a short message.

import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { Btn } from './ui';
import { colors } from '../theme/colors';

interface Props {
  children: React.ReactNode;
}

interface State {
  error: Error | null;
}

export class ErrorBoundary extends React.Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo): void {
    // Last-resort log — no crash reporter is wired yet; this is where one
    // would forward `error` + `info.componentStack`.
    console.error('[ErrorBoundary]', error, info?.componentStack ?? '');
  }

  private reset = () => this.setState({ error: null });

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;
    return (
      <View style={styles.root}>
        <Ionicons name="warning-outline" size={40} color={colors.warning} />
        <Text style={styles.title}>Something went wrong</Text>
        <Text style={styles.sub} numberOfLines={3}>
          {error.message || 'An unexpected error occurred.'}
        </Text>
        <View style={styles.retry}>
          <Btn title="Try again" onPress={this.reset} small />
        </View>
      </View>
    );
  }
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    backgroundColor: colors.bg,
    alignItems: 'center',
    justifyContent: 'center',
    padding: 32,
  },
  title: {
    color: colors.text,
    fontSize: 18,
    fontWeight: '800',
    marginTop: 16,
  },
  sub: {
    color: colors.muted,
    fontSize: 13,
    lineHeight: 19,
    textAlign: 'center',
    marginTop: 10,
  },
  retry: { marginTop: 24 },
});
