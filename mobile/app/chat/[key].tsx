/**
 * The conversation.
 *
 * A pending user message is rendered optimistically so the thread never stalls
 * on a slow model call, and rolled back if the send fails.
 */

import { Ionicons } from '@expo/vector-icons';
import * as Haptics from 'expo-haptics';
import { useLocalSearchParams, useNavigation, useRouter } from 'expo-router';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { InsufficientCoinsError, api } from '@/api/client';
import type { Character, ChatMessage } from '@/api/types';
import { ReportSheet } from '@/components/ReportSheet';
import { ErrorView, Loading, Screen } from '@/components/ui';
import { useSession } from '@/state/session';
import { colors, radius, space, type } from '@/theme';

type Pending = ChatMessage & { pending?: true };

export default function ConversationScreen() {
  const { key } = useLocalSearchParams<{ key: string }>();
  const router = useRouter();
  const navigation = useNavigation();
  const insets = useSafeAreaInsets();
  const { setCoins, user } = useSession();

  const [character, setCharacter] = useState<Character | null>(null);
  const [messages, setMessages] = useState<Pending[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const [reportTarget, setReportTarget] = useState<number | null>(null);
  const listRef = useRef<FlatList<Pending>>(null);

  const load = useCallback(async () => {
    if (!key) return;
    try {
      const history = await api.chatHistory(key);
      setCharacter(history.character);
      setMessages(history.messages);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [key]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!character) return;
    navigation.setOptions({
      title: character.name,
      headerRight: () => (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Conversation options"
          hitSlop={12}
          onPress={() =>
            Alert.alert(character.name, undefined, [
              {
                text: 'Start over',
                style: 'destructive',
                onPress: async () => {
                  await api.chatReset(character.key);
                  setMessages([]);
                },
              },
              { text: 'Cancel', style: 'cancel' },
            ])
          }
        >
          <Ionicons name="ellipsis-horizontal" size={20} color={colors.text} />
        </Pressable>
      ),
    });
  }, [character, navigation]);

  const send = async () => {
    const text = draft.trim();
    if (!text || !character || sending) return;

    const optimistic: Pending = {
      id: -Date.now(),
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
      pending: true,
    };

    setDraft('');
    setSending(true);
    setMessages((prev) => [...(prev ?? []), optimistic]);
    void Haptics.selectionAsync();

    try {
      const result = await api.chatSend(character.key, text);
      setCoins(result.coins);
      setCharacter((prev) =>
        prev ? { ...prev, free_messages_left: result.free_messages_left } : prev,
      );
      setMessages((prev) => [
        ...(prev ?? []).map((m) => (m.id === optimistic.id ? { ...m, pending: undefined } : m)),
        result.reply,
      ]);
    } catch (e) {
      setMessages((prev) => (prev ?? []).filter((m) => m.id !== optimistic.id));
      setDraft(text);

      if (e instanceof InsufficientCoinsError) {
        Alert.alert('Out of coins', 'You have used your free messages for today.', [
          { text: 'Not now', style: 'cancel' },
          { text: 'Get coins', onPress: () => router.push('/store') },
        ]);
      } else {
        Alert.alert('Message not sent', (e as Error).message);
      }
    } finally {
      setSending(false);
    }
  };

  if (error && !messages) {
    return (
      <Screen>
        <ErrorView message={error} onRetry={() => void load()} />
      </Screen>
    );
  }
  if (!messages || !character) return <Loading />;

  const thread: Pending[] = messages.length
    ? messages
    : [
        {
          id: -1,
          role: 'assistant',
          content: character.greeting,
          created_at: new Date().toISOString(),
        },
      ];

  return (
    <Screen>
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={insets.top + 44}
      >
        <FlatList
          ref={listRef}
          data={thread}
          keyExtractor={(item) => String(item.id)}
          contentContainerStyle={{ padding: space(4), gap: space(3) }}
          onContentSizeChange={() => listRef.current?.scrollToEnd({ animated: true })}
          renderItem={({ item }) => {
            const mine = item.role === 'user';
            return (
              <Pressable
                onLongPress={() => (mine ? undefined : setReportTarget(item.id))}
                delayLongPress={350}
                style={[styles.bubbleRow, mine ? styles.rowMine : styles.rowTheirs]}
              >
                <View
                  style={[
                    styles.bubble,
                    mine ? styles.bubbleMine : styles.bubbleTheirs,
                    item.pending && { opacity: 0.55 },
                  ]}
                >
                  <Text style={[styles.bubbleText, mine && { color: colors.text }]}>
                    {item.content}
                  </Text>
                </View>
              </Pressable>
            );
          }}
          ListFooterComponent={
            sending ? (
              <View style={[styles.bubbleRow, styles.rowTheirs]}>
                <View style={[styles.bubble, styles.bubbleTheirs, styles.typing]}>
                  <ActivityIndicator size="small" color={colors.textDim} />
                </View>
              </View>
            ) : null
          }
        />

        <View style={[styles.composer, { paddingBottom: insets.bottom + space(3) }]}>
          <Text style={styles.allowance}>
            {character.free_messages_left > 0
              ? `${character.free_messages_left} free messages left today`
              : `1 coin per message  ·  ${user?.coins ?? 0} left`}
          </Text>
          <View style={styles.inputRow}>
            <TextInput
              style={styles.input}
              value={draft}
              onChangeText={setDraft}
              placeholder={`Say something to ${character.name}…`}
              placeholderTextColor={colors.textFaint}
              multiline
              maxLength={2000}
              editable={!sending}
            />
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Send"
              onPress={send}
              disabled={!draft.trim() || sending}
              style={[styles.sendButton, (!draft.trim() || sending) && { opacity: 0.4 }]}
            >
              <Ionicons name="arrow-up" size={20} color={colors.text} />
            </Pressable>
          </View>
          <Text style={styles.disclaimer}>
            {character.name} is a fictional character. Replies are AI-generated. Long-press a
            message to report it.
          </Text>
        </View>
      </KeyboardAvoidingView>

      <ReportSheet
        visible={reportTarget !== null}
        kind="chat"
        target={`${character.key}:message:${reportTarget}`}
        onClose={() => setReportTarget(null)}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  bubbleRow: { flexDirection: 'row' },
  rowMine: { justifyContent: 'flex-end' },
  rowTheirs: { justifyContent: 'flex-start' },
  bubble: { maxWidth: '82%', padding: space(3.5), borderRadius: radius.md },
  bubbleMine: { backgroundColor: colors.accentSoft, borderBottomRightRadius: radius.sm },
  bubbleTheirs: {
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    borderBottomLeftRadius: radius.sm,
  },
  bubbleText: { ...type.body, color: colors.text },
  typing: { paddingVertical: space(4), paddingHorizontal: space(6) },
  composer: {
    borderTopWidth: 1,
    borderTopColor: colors.border,
    backgroundColor: colors.bg,
    padding: space(3),
    gap: space(2),
  },
  allowance: { ...type.micro, color: colors.gold, paddingHorizontal: space(1) },
  inputRow: { flexDirection: 'row', alignItems: 'flex-end', gap: space(2) },
  input: {
    flex: 1,
    maxHeight: 120,
    minHeight: 44,
    borderRadius: radius.lg,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: space(4),
    paddingTop: space(3),
    paddingBottom: space(3),
    color: colors.text,
    ...type.body,
  },
  sendButton: {
    width: 44,
    height: 44,
    borderRadius: radius.pill,
    backgroundColor: colors.accent,
    alignItems: 'center',
    justifyContent: 'center',
  },
  disclaimer: { ...type.small, color: colors.textFaint, fontSize: 11, paddingHorizontal: space(1) },
});
