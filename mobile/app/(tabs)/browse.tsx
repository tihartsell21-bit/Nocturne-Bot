/** Series catalog. */

import { Image } from 'expo-image';
import { useFocusEffect, useRouter } from 'expo-router';
import React, { useCallback, useState } from 'react';
import { FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api, mediaUrl } from '@/api/client';
import type { Series } from '@/api/types';
import { CoinBadge, EmptyState, ErrorView, Loading, Screen } from '@/components/ui';
import { useSession } from '@/state/session';
import { colors, radius, space, type } from '@/theme';

export default function BrowseScreen() {
  const router = useRouter();
  const { user } = useSession();
  const insets = useSafeAreaInsets();
  const [series, setSeries] = useState<Series[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      setSeries(await api.seriesList());
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      if (series === null) void load();
    }, [series, load]),
  );

  if (error && !series) {
    return (
      <Screen>
        <ErrorView message={error} onRetry={() => void load()} />
      </Screen>
    );
  }
  if (!series) return <Loading />;

  return (
    <Screen>
      <FlatList
        data={series}
        keyExtractor={(item) => item.slug}
        contentContainerStyle={{ padding: space(4), paddingTop: insets.top + space(4), gap: space(4) }}
        ListHeaderComponent={
          <View style={styles.head}>
            <Text style={styles.title}>Series</Text>
            <CoinBadge coins={user?.coins ?? 0} onPress={() => router.push('/store')} />
          </View>
        }
        ListEmptyComponent={
          <EmptyState icon="albums-outline" title="Nothing published yet" />
        }
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            tintColor={colors.textDim}
            onRefresh={async () => {
              setRefreshing(true);
              await load();
              setRefreshing(false);
            }}
          />
        }
        renderItem={({ item }) => (
          <Pressable
            accessibilityRole="button"
            onPress={() => router.push(`/series/${item.slug}`)}
            style={({ pressed }) => [styles.card, pressed && { opacity: 0.8 }]}
          >
            <Image source={mediaUrl(item.cover_url)} style={styles.cover} contentFit="cover" transition={200} />
            <View style={styles.cardBody}>
              <Text style={styles.cardTitle} numberOfLines={2}>
                {item.title}
              </Text>
              <Text style={styles.cardTagline} numberOfLines={3}>
                {item.tagline}
              </Text>
              <Text style={styles.cardMeta}>
                {item.episode_count} episodes
                {item.character_key ? '  ·  Talk to the lead' : ''}
              </Text>
            </View>
          </Pressable>
        )}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  head: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: space(2),
  },
  title: { ...type.display, color: colors.text },
  card: {
    flexDirection: 'row',
    gap: space(4),
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    overflow: 'hidden',
  },
  cover: { width: 104, height: 148, backgroundColor: colors.surfaceHi },
  cardBody: { flex: 1, padding: space(4), gap: space(2), justifyContent: 'center' },
  cardTitle: { ...type.heading, color: colors.text },
  cardTagline: { ...type.small, color: colors.textDim, lineHeight: 19 },
  cardMeta: { ...type.micro, color: colors.textFaint },
});
