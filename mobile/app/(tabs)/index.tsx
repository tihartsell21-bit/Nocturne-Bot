/** The vertical reel feed — the acquisition surface. */

import { useFocusEffect, useRouter } from 'expo-router';
import React, { useCallback, useMemo, useRef, useState } from 'react';
import { FlatList, RefreshControl, StyleSheet, View, useWindowDimensions, type ViewToken } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from '@/api/client';
import type { FeedItem } from '@/api/types';
import { ReportSheet } from '@/components/ReportSheet';
import { CoinBadge, EmptyState, ErrorView, Loading, Screen } from '@/components/ui';
import { useSession } from '@/state/session';
import { ReelPlayer } from '@/components/ReelPlayer';
import { colors, space } from '@/theme';

export default function FeedScreen() {
  const router = useRouter();
  const { user, refresh } = useSession();
  const insets = useSafeAreaInsets();
  const { height: windowHeight } = useWindowDimensions();

  const [items, setItems] = useState<FeedItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
  const [reporting, setReporting] = useState<FeedItem | null>(null);
  const [focused, setFocused] = useState(true);

  // Tab bar sits on top of the page, so a page is the window minus the bar.
  const pageHeight = windowHeight - insets.bottom - 49;

  const load = useCallback(async () => {
    try {
      setItems(await api.feed());
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      setFocused(true);
      if (items === null) void load();
      void refresh();
      // Pause playback when the user moves to another tab.
      return () => setFocused(false);
    }, [items, load, refresh]),
  );

  const onRefresh = async () => {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  };

  const viewabilityConfig = useRef({ itemVisiblePercentThreshold: 60 }).current;
  const onViewableItemsChanged = useRef(({ viewableItems }: { viewableItems: ViewToken[] }) => {
    const first = viewableItems[0];
    if (first?.index != null) setActiveIndex(first.index);
  }).current;

  const renderItem = useCallback(
    ({ item, index }: { item: FeedItem; index: number }) => (
      <ReelPlayer
        item={item}
        height={pageHeight}
        active={focused && index === activeIndex}
        onOpenSeries={() => router.push(`/series/${item.series.slug}`)}
        onTalk={
          item.series.character_key
            ? () => router.push(`/chat/${item.series.character_key}`)
            : undefined
        }
        onReport={() => setReporting(item)}
      />
    ),
    [activeIndex, focused, pageHeight, router],
  );

  const getItemLayout = useCallback(
    (_: unknown, index: number) => ({ length: pageHeight, offset: pageHeight * index, index }),
    [pageHeight],
  );

  const header = useMemo(
    () => (
      <View style={[styles.header, { top: insets.top + space(2) }]} pointerEvents="box-none">
        <CoinBadge coins={user?.coins ?? 0} onPress={() => router.push('/store')} />
      </View>
    ),
    [insets.top, router, user?.coins],
  );

  if (error && !items) {
    return (
      <Screen>
        <ErrorView message={error} onRetry={() => void load()} />
      </Screen>
    );
  }
  if (!items) return <Loading />;
  if (items.length === 0) {
    return (
      <Screen>
        <EmptyState icon="film-outline" title="No episodes yet" body="New drops land here first." />
      </Screen>
    );
  }

  return (
    <Screen>
      <FlatList
        data={items}
        keyExtractor={(item) => String(item.episode.id)}
        renderItem={renderItem}
        pagingEnabled
        snapToInterval={pageHeight}
        snapToAlignment="start"
        decelerationRate="fast"
        showsVerticalScrollIndicator={false}
        getItemLayout={getItemLayout}
        onViewableItemsChanged={onViewableItemsChanged}
        viewabilityConfig={viewabilityConfig}
        // Keeping neighbours mounted makes the next swipe instant; more than
        // this and several video surfaces compete for the decoder.
        windowSize={3}
        maxToRenderPerBatch={2}
        initialNumToRender={1}
        removeClippedSubviews
        refreshControl={
          <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.textDim} />
        }
      />
      {header}
      <ReportSheet
        visible={reporting !== null}
        kind="episode"
        target={reporting ? `episode:${reporting.episode.id}` : ''}
        onClose={() => setReporting(null)}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: {
    position: 'absolute',
    right: space(4),
    flexDirection: 'row',
  },
});
