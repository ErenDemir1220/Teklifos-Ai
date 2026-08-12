import React, { useState } from 'react';
import { StyleSheet, View, Text, Platform } from 'react-native';
import { CameraView, useCameraPermissions } from 'expo-camera';
import { router } from 'expo-router';

import { Button, Notice, SectionTitle } from '@/ui/components';
import { palette, spacing, radius } from '@/ui/theme';

export default function ScanScreen() {
  const [permission, requestPermission] = useCameraPermissions();
  const [scanned, setScanned] = useState(false);

  if (!permission) {
    return <View style={styles.fallbackContainer} />;
  }

  if (!permission.granted) {
    return (
      <View style={styles.fallbackContainer}>
        <SectionTitle title="Kamera İzni Gerekli" description="QR kodları tarayabilmek için kameraya erişim izni vermeniz gerekiyor." />
        <Button title="İzin ver" onPress={requestPermission} />
        <Button title="Geri dön" onPress={() => router.back()} variant="ghost" />
      </View>
    );
  }

  const handleBarCodeScanned = ({ data }: { type: string; data: string }) => {
    setScanned(true);
    try {
      const url = new URL(data);
      if (url.protocol.includes('esnafos') || url.hostname.includes('teklifos')) {
        let token = url.pathname.replace('/', '') || url.hostname;
        if (url.protocol.includes('esnafos') && url.hostname === 'resolve') {
          token = url.pathname.replace('/', '');
        }
        if (token) {
          router.replace(`/?view=work-orders&public_token=${token}`);
          return;
        }
      }
      alert('Geçersiz QR Kod.');
    } catch (e) {
      alert('Geçersiz QR Kod formatı.');
    }
    setTimeout(() => setScanned(false), 2000);
  };

  return (
    <View style={styles.container}>
      <CameraView
        onBarcodeScanned={scanned ? undefined : handleBarCodeScanned}
        barcodeScannerSettings={{
          barcodeTypes: ["qr"],
        }}
        style={StyleSheet.absoluteFill}
      />
      <View style={styles.overlay}>
        <View style={styles.scanFrame} />
        <Text style={styles.instructionText}>QR kodu çerçevenin içine hizalayın</Text>
      </View>
      {scanned && (
        <View style={styles.actionOverlay}>
          <Button title="Tekrar tara" onPress={() => setScanned(false)} variant="secondary" />
        </View>
      )}
      <View style={styles.header}>
        <Button title="Kapat" onPress={() => router.back()} variant="ghost" />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: palette.ink,
  },
  fallbackContainer: {
    flex: 1,
    justifyContent: 'center',
    padding: spacing.xl,
    gap: spacing.lg,
    backgroundColor: palette.surface,
  },
  overlay: {
    ...StyleSheet.absoluteFill,
    justifyContent: 'center',
    alignItems: 'center',
    gap: spacing.xl,
  },
  scanFrame: {
    width: 250,
    height: 250,
    borderWidth: 2,
    borderColor: palette.primarySoft,
    borderRadius: radius.md,
    backgroundColor: 'rgba(255,255,255,0.1)',
  },
  instructionText: {
    color: palette.white,
    fontSize: 16,
    fontWeight: '700',
    backgroundColor: 'rgba(0,0,0,0.6)',
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.sm,
    borderRadius: radius.pill,
  },
  header: {
    position: 'absolute',
    top: 50,
    right: 20,
    zIndex: 10,
    backgroundColor: 'rgba(255,255,255,0.9)',
    borderRadius: radius.md,
  },
  actionOverlay: {
    position: 'absolute',
    bottom: 50,
    alignSelf: 'center',
    zIndex: 10,
  },
});
