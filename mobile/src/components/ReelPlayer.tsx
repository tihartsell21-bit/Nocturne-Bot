/**
 * One full-screen episode in the vertical feed.
 *
 * Only the visible item plays. Muted autoplay would kill a drama app, so audio
 * is on by default and the tap target toggles it — the same bargain every app
 * in this category makes.
 */

import { Ionicons } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { useVideoPlayer, VideoView } from 'expo-video';
import React, { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { mediaUrl } from '@/api/client';
import type { FeedItem } from '@/api/types';
import { colors, radius, space, type } from '@/theme';

type Props = {
  item: FeedItem;
  height: number;
  active: boolean;
  onOpenSeries: () => void;
  onTalk?: () => void;
  onReport: () => void;
};

export function ReelPlayer({ item, height, active, onOpenSeries, onTalk, onReport }: Props) {
  const { episode, series } = item;
  const [muted, setMuted] = useState(false);

  const player = useVideoPlayer(episode.video_url ?? null, (instance) => {
    instance.loop = true;
    instance.muted = false;
  });

  useEffect(() => {
    if (!player) return;
    if (active) {
      player.play();
    } else {
      player.pause();
      // Rewind so a returning viewer gets the hook again, not the middle.
      player.currentTime = 0;
    }
  }, [active, player]);

  useEffect(() => {
    if (player) player.muted = muted;
  }, [muted, player]);

  return (
    <View style={[styles.page, { height }]}>
      {episode.video_url ? (
        <Pressable style={StyleSheet.absoluteFill} onPress={() => setMuted((m) => !m)}>
          <VideoView
            style={StyleSheet.absoluteFill}
            player={player}
            contentFit="cover"
            nativeControls={false}
            accessibilityLabel={`${series.title}, episode ${episode.number}`}
          />
        </Pressable>
      ) : (
        <Image
          source={mediaUrl(episode.thumb_url)}
          style={StyleSheet.absoluteFill}
          contentFit="cover"
          transition={200}
        />
      )}

      <View style={styles.scrim} pointerEvents="none" />

      {muted ? (
        <View style={styles.mutedPill} pointerEvents="none">
          <Ionicons name="volume-mute" size={14} color={colors.text} />
          <Text style={styles.mutedText}>Muted</Text>
        </View>
      ) : null}

      <View style={styles.rail}>
        {onTalk ? (
          <Pressable style={styles.railButton} onPress={onTalk} accessibilityRole="button" accessibilityLabel="Talk to this character">
            <Ionicons name="chatbubble-ellipses" size={26} color={colors.text} />
            <Text style={styles.railLabel}>Talk</Text>
          </Pressable>
        ) : null}
        <Pressable style={styles.railButton} onPress={onOpenSeries} accessibilityRole="button" accessibilityLabel="All episodes">
          <Ionicons name="list" size={26} color={colors.text} />
          <Text style={styles.railLabel}>Episodes</Text>
        </Pressable>
        <Pressable style={styles.railButton} onPress={onReport} accessibilityRole="button" accessibilityLabel="Report this episode">
          <Ionicons name="flag-outline" size={24} color={colors.textDim} />
          <Text style={styles.railLabel}>Report</Text>
        </Pressable>
      </View>

      <Pressable style={styles.meta} onPress={onOpenSeries} accessibilityRole="button">
        <Text style={styles.episodeTag}>EPISODE {episode.number}</Text>
        <Text style={styles.seriesTitle}>{series.title}</Text>
        <Text style={styles.episodeTitle} numberOfLines={2}>
          {episode.title}
        </Text>
        <Text style={styles.tagline} numberOfLines={2}>
          {series.tagline}
        </Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  page: { width: '100%', backgroundColor: '#000', justifyContent: 'flex-end' },
  scrim: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: 'rgba(0,0,0,0.28)',
  },
  mutedPill: {
    position: 'absolute',
    top: space(14),
    alignSelf: 'center',
    flexDirection: 'row',
    alignItems: 'center',
    gap: space(1.5),
    backgroundColor: colors.overlay,
    paddingVertical: space(1.5),
    paddingHorizontal: space(3),
    borderRadius: radius.pill,
  },
  mutedText: { ...type.micro, color: colors.text },
  rail: {
    position: 'absolute',
    right: space(4),
    bottom: space(34),
    alignItems: 'center',
    gap: space(6),
  },
  railButton: { alignItems: 'center', gap: space(1) },
  railLabel: { ...type.micro, color: colors.text, fontSize: 10 },
  meta: { padding: space(5), paddingRight: space(20), gap: space(1) },
  episodeTag: { ...type.micro, color: colors.gold },
  seriesTitle: { ...type.title, color: colors.text },
  episodeTitle: { ...type.body, color: colors.text, fontWeight: '600' },
  tagline: { ...type.small, color: colors.textDim, marginTop: space(1) },
});
