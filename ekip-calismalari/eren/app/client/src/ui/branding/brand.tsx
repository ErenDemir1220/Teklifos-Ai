import { StyleSheet, Text, View } from 'react-native';

import { palette, spacing } from '../theme';

export function Brand() {
  return (
    <View style={styles.brand}>
      <View style={styles.mark}>
        <Text style={styles.markText}>T</Text>
      </View>
      <View>
        <Text style={styles.name}>TEKLİFOS AI</Text>
        <Text style={styles.tagline}>Teknik servisini tek yerden yönet</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  brand: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  mark: {
    width: 42,
    height: 42,
    borderRadius: 14,
    backgroundColor: palette.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  markText: { color: palette.white, fontSize: 22, fontWeight: '900' },
  name: { color: palette.ink, fontSize: 18, fontWeight: '800' },
  tagline: { color: palette.inkMuted, fontSize: 11, marginTop: 1 },
});
