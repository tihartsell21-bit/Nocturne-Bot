/**
 * Content reporting.
 *
 * Play's Generative AI policy requires an in-app way to flag offensive output,
 * so this is reachable from every chat message and every episode.
 */

import React, { useState } from 'react';
import { Modal, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { api } from '@/api/client';
import { Button } from '@/components/ui';
import { colors, radius, space, type } from '@/theme';

const REASONS = [
  'Sexually explicit',
  'Harassment or hate',
  'Violent or dangerous',
  'Involves a minor',
  'Something else',
];

type Props = {
  visible: boolean;
  kind: 'chat' | 'episode';
  target: string;
  onClose: () => void;
};

export function ReportSheet({ visible, kind, target, onClose }: Props) {
  const [reason, setReason] = useState<string | null>(null);
  const [detail, setDetail] = useState('');
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);

  const close = () => {
    setReason(null);
    setDetail('');
    setSent(false);
    onClose();
  };

  const submit = async () => {
    if (!reason) return;
    setBusy(true);
    try {
      await api.report(kind, target, reason, detail.trim());
      setSent(true);
    } catch {
      // A failed report should never look like a successful one.
      setSent(false);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={close}>
      <Pressable style={styles.backdrop} onPress={close} accessibilityLabel="Close" />
      <View style={styles.sheet}>
        {sent ? (
          <>
            <Text style={styles.title}>Report received</Text>
            <Text style={styles.body}>
              Thank you. We review every report, and we act on the ones that need it.
            </Text>
            <Button label="Done" onPress={close} />
          </>
        ) : (
          <>
            <Text style={styles.title}>Report this content</Text>
            <Text style={styles.body}>What was wrong with it?</Text>
            <View style={styles.reasons}>
              {REASONS.map((option) => (
                <Pressable
                  key={option}
                  accessibilityRole="radio"
                  accessibilityState={{ selected: reason === option }}
                  onPress={() => setReason(option)}
                  style={[styles.reason, reason === option && styles.reasonActive]}
                >
                  <Text style={[styles.reasonText, reason === option && styles.reasonTextActive]}>
                    {option}
                  </Text>
                </Pressable>
              ))}
            </View>
            <TextInput
              style={styles.input}
              placeholder="Anything else we should know? (optional)"
              placeholderTextColor={colors.textFaint}
              value={detail}
              onChangeText={setDetail}
              multiline
              maxLength={2000}
            />
            <View style={styles.actions}>
              <Button label="Cancel" variant="ghost" onPress={close} style={{ flex: 1 }} />
              <Button
                label="Send report"
                onPress={submit}
                disabled={!reason}
                busy={busy}
                style={{ flex: 1 }}
              />
            </View>
          </>
        )}
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: colors.scrim },
  sheet: {
    backgroundColor: colors.surface,
    borderTopLeftRadius: radius.lg,
    borderTopRightRadius: radius.lg,
    padding: space(6),
    gap: space(3),
    borderTopWidth: 1,
    borderColor: colors.border,
  },
  title: { ...type.title, color: colors.text },
  body: { ...type.body, color: colors.textDim },
  reasons: { gap: space(2) },
  reason: {
    paddingVertical: space(3),
    paddingHorizontal: space(4),
    borderRadius: radius.md,
    backgroundColor: colors.surfaceHi,
    borderWidth: 1,
    borderColor: colors.border,
  },
  reasonActive: { borderColor: colors.accent, backgroundColor: colors.accentSoft },
  reasonText: { ...type.body, color: colors.textDim },
  reasonTextActive: { color: colors.text, fontWeight: '600' },
  input: {
    minHeight: 76,
    borderRadius: radius.md,
    backgroundColor: colors.surfaceHi,
    borderWidth: 1,
    borderColor: colors.border,
    padding: space(3),
    color: colors.text,
    textAlignVertical: 'top',
    ...type.body,
  },
  actions: { flexDirection: 'row', gap: space(3), marginTop: space(1) },
});
