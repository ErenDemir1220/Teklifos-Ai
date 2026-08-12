import { ActivityIndicator, StyleSheet, View } from 'react-native';

import { palette } from '../theme';

export function FullPageLoader({ label = 'Yükleniyor' }: { label?: string }) {
  return (
    <View style={styles.container}>
      <ActivityIndicator
        accessibilityLabel={label}
        accessibilityRole="progressbar"
        color={palette.primary}
        size="large"
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: palette.canvas,
  },
});
