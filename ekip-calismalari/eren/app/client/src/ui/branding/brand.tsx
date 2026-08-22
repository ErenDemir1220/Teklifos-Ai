import { StyleSheet, Text, View } from 'react-native';

import { palette, radius, spacing } from '../theme';

export function Brand() {
  return (
    <View style={styles.brand}>
      <View style={styles.mark}>
        <Text style={styles.markText}>T</Text>
      </View>
      <View>
        <Text style={styles.name}>TeklifOS</Text>
        <Text style={styles.tagline}>Teknik servis operasyon yönetimi</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  brand: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  mark: {
    width: 36,
    height: 36,
    borderRadius: radius.sm,
    backgroundColor: palette.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  markText: { color: palette.white, fontSize: 18, fontWeight: '800' },
  name: { color: palette.ink, fontSize: 17, fontWeight: '800', letterSpacing: -0.2 },
  tagline: { color: palette.inkMuted, fontSize: 12, marginTop: 1 },
});
