/** Coin store. All purchases go through Google Play Billing. */

import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { api } from '@/api/client';
import type { CoinPack } from '@/api/types';
import { Button, CoinBadge, ErrorView, Loading, Screen } from '@/components/ui';
import { useBilling } from '@/state/billing';
import { useSession } from '@/state/session';
import { colors, radius, space, type } from '@/theme';

export default function StoreScreen() {
  const router = useRouter();
  const { user, setCoins, refresh } = useSession();
  const [packs, setPacks] = useState<CoinPack[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [claiming, setClaiming] = useState<'daily' | 'ad' | null>(null);

  const billing = useBilling(packs ?? [], setCoins);

  useEffect(() => {
    (async () => {
      try {
        setPacks(await api.packs());
      } catch (e) {
        setError((e as Error).message);
      }
    })();
  }, []);

  const claimDaily = async () => {
    setClaiming('daily');
    try {
      const reward = await api.claimDaily();
      setCoins(reward.coins);
      await refresh();
    } finally {
      setClaiming(null);
    }
  };

  const claimAd = async () => {
    setClaiming('ad');
    try {
      // A rewarded-ad SDK slots in here; until then the grant is server-capped
      // per day, so this cannot be farmed.
      const reward = await api.claimAdReward();
      setCoins(reward.coins);
      await refresh();
    } finally {
      setClaiming(null);
    }
  };

  if (error && !packs) {
    return (
      <Screen>
        <ErrorView message={error} />
      </Screen>
    );
  }
  if (!packs) return <Loading />;

  const purchasing =
    billing.state.status === 'purchasing' || billing.state.status === 'verifying';

  return (
    <Screen>
      <ScrollView contentContainerStyle={{ padding: space(4), gap: space(4) }}>
        <View style={styles.balance}>
          <Text style={styles.balanceLabel}>Your balance</Text>
          <CoinBadge coins={user?.coins ?? 0} />
        </View>

        <View style={styles.freeCard}>
          <Text style={styles.sectionTitle}>Free coins</Text>
          <View style={styles.freeRow}>
            <View style={{ flex: 1 }}>
              <Text style={styles.freeTitle}>Daily check-in</Text>
              <Text style={styles.freeBody}>
                {user?.daily_available ? 'Ready to claim' : 'Come back tomorrow'}
              </Text>
            </View>
            <Button
              label={user?.daily_available ? 'Claim' : 'Claimed'}
              variant="secondary"
              disabled={!user?.daily_available}
              busy={claiming === 'daily'}
              onPress={claimDaily}
            />
          </View>
          <View style={styles.freeRow}>
            <View style={{ flex: 1 }}>
              <Text style={styles.freeTitle}>Watch an ad</Text>
              <Text style={styles.freeBody}>
                {(user?.ad_rewards_left ?? 0) > 0
                  ? `${user?.ad_rewards_left} left today`
                  : 'None left today'}
              </Text>
            </View>
            <Button
              label="Watch"
              variant="secondary"
              disabled={(user?.ad_rewards_left ?? 0) === 0}
              busy={claiming === 'ad'}
              onPress={claimAd}
            />
          </View>
        </View>

        <Text style={styles.sectionTitle}>Coin packs</Text>

        {!billing.available ? (
          <Text style={styles.notice}>Purchases are only available in the mobile app.</Text>
        ) : !billing.connected ? (
          <Text style={styles.notice}>Connecting to Google Play…</Text>
        ) : null}

        {packs.map((pack) => {
          const price = billing.priceFor(pack.product_id);
          const total = pack.coins + pack.bonus;
          return (
            <Pressable
              key={pack.product_id}
              accessibilityRole="button"
              accessibilityLabel={`Buy ${total} coins${price ? ` for ${price}` : ''}`}
              disabled={purchasing || !billing.connected}
              onPress={() => void billing.buy(pack.product_id)}
              style={({ pressed }) => [
                styles.pack,
                pack.best && styles.packBest,
                (pressed || purchasing) && { opacity: 0.75 },
              ]}
            >
              <Ionicons name="ellipse" size={16} color={colors.gold} />
              <View style={{ flex: 1 }}>
                <Text style={styles.packCoins}>{total.toLocaleString()} coins</Text>
                {pack.tag ? <Text style={styles.packTag}>{pack.tag}</Text> : null}
              </View>
              <Text style={styles.packPrice}>{price || '—'}</Text>
            </Pressable>
          );
        })}

        {billing.state.status === 'verifying' ? (
          <Text style={styles.notice}>Confirming your purchase…</Text>
        ) : null}
        {billing.state.status === 'granted' ? (
          <Text style={styles.success}>
            {billing.state.coinsGranted.toLocaleString()} coins added.
          </Text>
        ) : null}
        {billing.state.status === 'failed' ? (
          <Text style={styles.failure}>{billing.state.message}</Text>
        ) : null}

        <Text style={styles.smallprint}>
          Coins are a digital item for use inside Eridian. They do not expire, have no cash
          value, and cannot be transferred or refunded once spent. Purchases are handled by
          Google Play.
        </Text>

        <Button label="Done" variant="secondary" onPress={() => router.back()} />
      </ScrollView>
    </Screen>
  );
}

const styles = StyleSheet.create({
  balance: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: space(4),
    borderRadius: radius.md,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  balanceLabel: { ...type.heading, color: colors.text },
  sectionTitle: { ...type.heading, color: colors.text },
  freeCard: {
    gap: space(3),
    padding: space(4),
    borderRadius: radius.md,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  freeRow: { flexDirection: 'row', alignItems: 'center', gap: space(3) },
  freeTitle: { ...type.body, color: colors.text, fontWeight: '600' },
  freeBody: { ...type.small, color: colors.textDim },
  pack: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space(3),
    padding: space(4),
    borderRadius: radius.md,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  packBest: { borderColor: colors.gold },
  packCoins: { ...type.heading, color: colors.text },
  packTag: { ...type.micro, color: colors.gold, marginTop: space(0.5) },
  packPrice: { ...type.heading, color: colors.text },
  notice: { ...type.small, color: colors.textDim, textAlign: 'center' },
  success: { ...type.body, color: colors.gold, textAlign: 'center' },
  failure: { ...type.small, color: colors.accent, textAlign: 'center' },
  smallprint: { ...type.small, color: colors.textFaint, fontSize: 11, lineHeight: 16 },
});
