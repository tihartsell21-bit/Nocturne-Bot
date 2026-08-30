/** Character roster. */

import { Image } from 'expo-image';
import { useFocusEffect, useRouter } from 'expo-router';
import React, { useCallback, useState } from 'react';
import { FlatList, Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api, mediaUrl } from '@/api/client';
import type { Character } from '@/api/types';
import { CoinBadge, ErrorView, Loading, Screen } from '@/components/ui';
import { useSession } from '@/state/session';
import { colors, radius, space, type } from '@/theme';

export default function CharactersScreen() {
  const router = useRouter();
  const { user } = useSession();
  const insets = useSafeAreaInsets();
  const [characters, setCharacters] = useState<Character[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setCharacters(await api.characters());
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      void load();
    }, [load]),
  );

  if (error && !characters) {
    return (
      <Screen>
        <ErrorView message={error} onRetry={() => void load()} />
      </Screen>
    );
  }
  if (!characters) return <Loading />;

  return (
    <Screen>
      <FlatList
        data={characters}
        keyExtractor={(item) => item.key}
        contentContainerStyle={{ padding: space(4), paddingTop: insets.top + space(4), gap: space(3) }}
        ListHeaderComponent={
          <View style={styles.head}>
            <View>
              <Text style={styles.title}>Talk</Text>
              <Text style={styles.sub}>They remember what you tell them.</Text>
            </View>
            <CoinBadge coins={user?.coins ?? 0} onPress={() => router.push('/store')} />
          </View>
        }
        renderItem={({ item }) => (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={`Talk to ${item.name}`}
            onPress={() => router.push(`/chat/${item.key}`)}
            style={({ pressed }) => [
              styles.card,
              { borderColor: pressed ? item.accent : colors.border },
            ]}
          >
            <Image source={mediaUrl(item.avatar_url)} style={styles.avatar} contentFit="cover" transition={200} />
            <View style={{ flex: 1, gap: space(1) }}>
              <Text style={styles.name}>{item.name}</Text>
              <Text style={styles.role} numberOfLines={2}>
                {item.title}
              </Text>
              <Text style={[styles.free, item.free_messages_left === 0 && { color: colors.textFaint }]}>
                {item.free_messages_left > 0
                  ? `${item.free_messages_left} free messages today`
                  : 'Free messages used — 1 coin each'}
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
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    marginBottom: space(3),
  },
  title: { ...type.display, color: colors.text },
  sub: { ...type.small, color: colors.textDim, marginTop: space(1) },
  card: {
    flexDirection: 'row',
    gap: space(4),
    padding: space(3),
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    borderWidth: 1,
  },
  avatar: { width: 62, height: 62, borderRadius: radius.pill, backgroundColor: colors.surfaceHi },
  name: { ...type.heading, color: colors.text },
  role: { ...type.small, color: colors.textDim },
  free: { ...type.micro, color: colors.gold, marginTop: space(1) },
});
