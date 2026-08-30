/** Account, legal links, and the deletion path Play requires. */

import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useRouter } from 'expo-router';
import React, { useCallback, useState } from 'react';
import { Alert, Linking, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Button, CoinBadge, Divider, Screen } from '@/components/ui';
import { useSession } from '@/state/session';
import { colors, radius, space, type } from '@/theme';

const SUPPORT_EMAIL = 'support@eridianhouse.com';

export default function ProfileScreen() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const { user, refresh, deleteAccount } = useSession();
  const [busy, setBusy] = useState(false);

  useFocusEffect(
    useCallback(() => {
      void refresh();
    }, [refresh]),
  );

  const confirmDelete = () => {
    Alert.alert(
      'Delete your account?',
      'This erases your conversations, your unlocked episodes and your coin balance. It cannot be undone, and unspent coins are not refundable.',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Delete everything',
          style: 'destructive',
          onPress: async () => {
            setBusy(true);
            try {
              await deleteAccount();
              router.replace('/');
            } catch (e) {
              Alert.alert('Could not delete', (e as Error).message);
            } finally {
              setBusy(false);
            }
          },
        },
      ],
    );
  };

  return (
    <Screen>
      <ScrollView contentContainerStyle={{ padding: space(4), paddingTop: insets.top + space(4), gap: space(4) }}>
        <Text style={styles.title}>You</Text>

        <View style={styles.card}>
          <View style={styles.rowBetween}>
            <Text style={styles.cardLabel}>Coins</Text>
            <CoinBadge coins={user?.coins ?? 0} onPress={() => router.push('/store')} />
          </View>
          <Divider />
          <View style={styles.rowBetween}>
            <Text style={styles.cardLabel}>Daily check-in</Text>
            <Text style={styles.cardValue}>
              {user?.daily_available ? 'Available' : 'Claimed today'}
            </Text>
          </View>
          <Divider />
          <View style={styles.rowBetween}>
            <Text style={styles.cardLabel}>Ad rewards left</Text>
            <Text style={styles.cardValue}>{user?.ad_rewards_left ?? 0}</Text>
          </View>
        </View>

        <Button label="Get coins" icon="add-circle" onPress={() => router.push('/store')} />

        <View style={styles.card}>
          <Link icon="document-text-outline" label="Terms of Use" onPress={() => router.push('/legal/terms')} />
          <Divider />
          <Link icon="lock-closed-outline" label="Privacy Policy" onPress={() => router.push('/legal/privacy')} />
          <Divider />
          <Link icon="sparkles-outline" label="How AI is used here" onPress={() => router.push('/legal/ai')} />
          <Divider />
          <Link
            icon="mail-outline"
            label="Contact support"
            onPress={() => void Linking.openURL(`mailto:${SUPPORT_EMAIL}`)}
          />
        </View>

        <View style={styles.card}>
          <Text style={styles.dangerTitle}>Delete account</Text>
          <Text style={styles.dangerBody}>
            Erases your conversations, unlocks and balance from our servers.
          </Text>
          <Button label="Delete my account" variant="secondary" busy={busy} onPress={confirmDelete} />
        </View>

        <Text style={styles.version}>Eridian 1.0.0 · Eridian House</Text>
      </ScrollView>
    </Screen>
  );
}

function Link({
  icon,
  label,
  onPress,
}: {
  icon: keyof typeof Ionicons.glyphMap;
  label: string;
  onPress: () => void;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      style={({ pressed }) => [styles.link, pressed && { opacity: 0.6 }]}
    >
      <Ionicons name={icon} size={18} color={colors.textDim} />
      <Text style={styles.linkLabel}>{label}</Text>
      <Ionicons name="chevron-forward" size={16} color={colors.textFaint} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  title: { ...type.display, color: colors.text },
  card: {
    padding: space(4),
    gap: space(3),
    borderRadius: radius.md,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  rowBetween: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  cardLabel: { ...type.body, color: colors.textDim },
  cardValue: { ...type.body, color: colors.text, fontWeight: '600' },
  link: { flexDirection: 'row', alignItems: 'center', gap: space(3) },
  linkLabel: { ...type.body, color: colors.text, flex: 1 },
  dangerTitle: { ...type.heading, color: colors.text },
  dangerBody: { ...type.small, color: colors.textDim },
  version: { ...type.small, color: colors.textFaint, textAlign: 'center' },
});
