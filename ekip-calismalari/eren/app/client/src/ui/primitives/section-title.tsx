import { StyleSheet, Text, View } from 'react-native';

import { palette, spacing } from '../theme';

export function SectionTitle({
  eyebrow,
  title,
  description,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
}) {
  return (
    <View style={styles.wrapper}>
      {eyebrow ? <Text style={styles.eyebrow}>{eyebrow}</Text> : null}
      <Text style={styles.title}>{title}</Text>
      {description ? <Text style={styles.description}>{description}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: { flexShrink: 1, minWidth: 0, gap: spacing.sm },
  eyebrow: { color: palette.accent, fontSize: 11, fontWeight: '900', letterSpacing: 1.4 },
  title: { color: palette.ink, fontSize: 24, lineHeight: 30, fontWeight: '900' },
  description: { color: palette.inkMuted, fontSize: 14, lineHeight: 21 },
});
