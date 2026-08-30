/**
 * Series detail and the unlock paywall.
 *
 * This is the conversion surface: a viewer arrives hooked by the free opening
 * episodes and meets the coin wall here.
 */

import { Ionicons } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { useLocalSearchParams, useNavigation, useRouter } from 'expo-router';
import React, { useCallback, useEffect, useState } from 'react';
import { Alert, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { InsufficientCoinsError, api, mediaUrl } from '@/api/client';
import type { Episode, SeriesDetail } from '@/api/types';
import { Button, CoinBadge, ErrorView, Loading, Screen, formatDuration } from '@/components/ui';
import { useSession } from '@/state/session';
import { colors, radius, space, type } from '@/theme';

export default function SeriesScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const router = useRouter();
  const navigation = useNavigation();
  const { user, setCoins } = useSession();

  const [detail, setDetail] = useState<SeriesDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [unlocking, setUnlocking] = useState<number | null>(null);

  const load = useCallback(async () => {
    if (!slug) return;
    try {
      setDetail(await api.series(slug));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [slug]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (detail) navigation.setOptions({ title: detail.title });
  }, [detail, navigation]);

  const unlock = async (episode: Episode) => {
    setUnlocking(episode.id);
    try {
      const result = await api.unlock(episode.id);
      setCoins(result.coins);
      setDetail((prev) =>
        prev
          ? {
              ...prev,
              episodes: prev.episodes.map((e) => (e.id === episode.id ? result.episode : e)),
            }
          : prev,
      );
    } catch (e) {
      if (e instanceof InsufficientCoinsError) {
        Alert.alert(
          'Not enough coins',
          `This episode costs ${e.needed} coins and you have ${e.balance}.`,
          [
            { text: 'Not now', style: 'cancel' },
            { text: 'Get coins', onPress: () => router.push('/store') },
          ],
        );
      } else {
        Alert.alert('Could not unlock', (e as Error).message);
      }
    } finally {
      setUnlocking(null);
    }
  };

  const play = (episode: Episode) => {
    if (episode.unlocked) {
      // Episodes play in the feed; deep-linking a single player is the next
      // iteration once real footage exists.
      router.push('/(tabs)');
      return;
    }
    void unlock(episode);
  };

  if (error && !detail) {
    return (
      <Screen>
        <ErrorView message={error} onRetry={() => void load()} />
      </Screen>
    );
  }
  if (!detail) return <Loading />;

  const nextLocked = detail.episodes.find((e) => !e.unlocked);

  return (
    <Screen>
      <ScrollView contentContainerStyle={{ paddingBottom: space(10) }}>
        <View style={styles.hero}>
          <Image source={mediaUrl(detail.cover_url)} style={styles.cover} contentFit="cover" transition={200} />
          <View style={styles.heroBody}>
            <Text style={styles.tagline}>{detail.tagline}</Text>
            <Text style={styles.meta}>{detail.episode_count} episodes</Text>
            <CoinBadge coins={user?.coins ?? 0} onPress={() => router.push('/store')} />
          </View>
        </View>

        <Text style={styles.synopsis}>{detail.synopsis}</Text>

        {detail.character_key ? (
          <Pressable
            accessibilityRole="button"
            style={styles.talkCard}
            onPress={() => router.push(`/chat/${detail.character_key}`)}
          >
            <Ionicons name="chatbubble-ellipses" size={22} color={colors.gold} />
            <View style={{ flex: 1 }}>
              <Text style={styles.talkTitle}>Talk to the lead</Text>
              <Text style={styles.talkBody}>Pick up where the episode left off.</Text>
            </View>
            <Ionicons name="chevron-forward" size={18} color={colors.textDim} />
          </Pressable>
        ) : null}

        {nextLocked ? (
          <View style={styles.continueCard}>
            <Text style={styles.continueLabel}>Next up</Text>
            <Text style={styles.continueTitle}>
              {nextLocked.number}. {nextLocked.title}
            </Text>
            <Button
              label={`Unlock for ${nextLocked.coin_cost} coins`}
              icon="lock-open"
              onPress={() => void unlock(nextLocked)}
              busy={unlocking === nextLocked.id}
            />
          </View>
        ) : null}

        <Text style={styles.sectionTitle}>Episodes</Text>
        {detail.episodes.map((episode) => (
          <Pressable
            key={episode.id}
            accessibilityRole="button"
            accessibilityLabel={
              episode.unlocked
                ? `Play episode ${episode.number}, ${episode.title}`
                : `Unlock episode ${episode.number} for ${episode.coin_cost} coins`
            }
            onPress={() => play(episode)}
            style={({ pressed }) => [styles.row, pressed && { opacity: 0.7 }]}
          >
            <Text style={styles.rowNumber}>{String(episode.number).padStart(2, '0')}</Text>
            <View style={{ flex: 1 }}>
              <Text style={styles.rowTitle} numberOfLines={1}>
                {episode.title}
              </Text>
              <Text style={styles.rowMeta}>
                {episode.duration_seconds ? formatDuration(episode.duration_seconds) : '—'}
                {episode.is_free ? '  ·  Free' : ''}
              </Text>
            </View>
            {episode.unlocked ? (
              <Ionicons name="play-circle" size={26} color={colors.text} />
            ) : (
              <View style={styles.price}>
                <Ionicons name="ellipse" size={9} color={colors.gold} />
                <Text style={styles.priceText}>{episode.coin_cost}</Text>
              </View>
            )}
          </Pressable>
        ))}
      </ScrollView>
    </Screen>
  );
}

const styles = StyleSheet.create({
  hero: { flexDirection: 'row', gap: space(4), padding: space(4) },
  cover: { width: 118, height: 168, borderRadius: radius.md, backgroundColor: colors.surfaceHi },
  heroBody: { flex: 1, gap: space(3), justifyContent: 'center', alignItems: 'flex-start' },
  tagline: { ...type.body, color: colors.text, fontWeight: '600' },
  meta: { ...type.micro, color: colors.textFaint },
  synopsis: { ...type.body, color: colors.textDim, paddingHorizontal: space(4) },
  talkCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space(3),
    margin: space(4),
    padding: space(4),
    borderRadius: radius.md,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  talkTitle: { ...type.heading, color: colors.text },
  talkBody: { ...type.small, color: colors.textDim },
  continueCard: {
    margin: space(4),
    marginTop: 0,
    padding: space(4),
    borderRadius: radius.md,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.accentSoft,
    gap: space(3),
  },
  continueLabel: { ...type.micro, color: colors.gold },
  continueTitle: { ...type.heading, color: colors.text },
  sectionTitle: {
    ...type.heading,
    color: colors.text,
    paddingHorizontal: space(4),
    paddingBottom: space(2),
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space(4),
    paddingVertical: space(3),
    paddingHorizontal: space(4),
  },
  rowNumber: { ...type.small, color: colors.textFaint, width: 24, fontVariant: ['tabular-nums'] },
  rowTitle: { ...type.body, color: colors.text },
  rowMeta: { ...type.small, color: colors.textFaint },
  price: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space(1),
    paddingVertical: space(1),
    paddingHorizontal: space(2.5),
    borderRadius: radius.pill,
    backgroundColor: colors.surfaceHi,
  },
  priceText: { ...type.small, color: colors.text, fontWeight: '700' },
});
