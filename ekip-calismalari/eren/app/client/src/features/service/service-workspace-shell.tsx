import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { Account, Workspace } from '@/api/types';
import {
  ActionRow,
  Brand,
  Button,
  Card,
} from '@/ui/components';
import { palette, radius, spacing } from '@/ui/theme';

export type ServiceWorkspaceView =
  | 'dashboard'
  | 'new-request'
  | 'work-orders'
  | 'pool'
  | 'appointments'
  | 'catalog'
  | 'team'
  | 'settings';

const navigationItems: readonly { value: ServiceWorkspaceView; label: string }[] = [
  { value: 'dashboard', label: 'Dashboard' },
  { value: 'new-request', label: 'Yeni Talep' },
  { value: 'work-orders', label: 'İş Emirleri' },
  { value: 'pool', label: 'Ortak Havuz' },
  { value: 'appointments', label: 'Randevular' },
  { value: 'catalog', label: 'Hizmet Kataloğu' },
  { value: 'team', label: 'Ekip' },
  { value: 'settings', label: 'Ayarlar' },
];

const roleLabels = {
  admin: 'Yönetici',
  editor: 'Servis çalışanı',
  viewer: 'Görüntüleyici',
} as const;

export function ServiceAccountHeader({
  account,
  disabled,
  onSignOut,
}: {
  account: Account;
  disabled: boolean;
  onSignOut(): void;
}) {
  return (
    <View style={styles.header}>
      <Brand />
      <View style={styles.headerRight}>
        <View style={styles.userInfo}>
          <Text style={styles.userName}>{account.display_name}</Text>
          <Text style={styles.userEmail}>{account.email}</Text>
        </View>
        <Button title="Çıkış" onPress={onSignOut} disabled={disabled} variant="ghost" compact />
      </View>
    </View>
  );
}

export function ServiceWorkspaceSwitcher({
  account,
  activeWorkspaceId,
  disabled,
  onChange,
}: {
  account: Account;
  activeWorkspaceId: string;
  disabled: boolean;
  onChange(workspaceId: string): void;
}) {
  if (account.workspaces.length <= 1) return null;
  return (
    <Card style={styles.switcherCard}>
      <Text style={styles.miniLabel}>AKTİF İŞLETME</Text>
      <ActionRow gap="sm">
        {account.workspaces.map((workspace) => (
          <Button
            key={workspace.id}
            title={`${workspace.name} · ${roleLabels[workspace.role]}`}
            onPress={() => onChange(workspace.id)}
            disabled={disabled}
            variant={workspace.id === activeWorkspaceId ? 'primary' : 'ghost'}
            compact
          />
        ))}
      </ActionRow>
    </Card>
  );
}

export function ServiceWorkspaceHero({ workspace }: { workspace: Workspace }) {
  return (
    <View style={styles.contextBar}>
      <View style={styles.contextInfo}>
        <Text style={styles.contextTitle}>{workspace.name}</Text>
        <Text style={styles.contextLabel}>Aktif işletme</Text>
      </View>
    </View>
  );
}

export function ServiceNavigation({
  activeView,
  disabled,
  onChange,
}: {
  activeView: ServiceWorkspaceView;
  disabled: boolean;
  onChange(view: ServiceWorkspaceView): void;
}) {
  return (
    <View style={styles.tabNavContainer} accessibilityRole="tablist">
      {navigationItems.map((item) => {
        const selected = item.value === activeView;
        return (
          <Pressable
            key={item.value}
            disabled={disabled}
            onPress={() => onChange(item.value)}
            accessibilityRole="tab"
            accessibilityState={{ selected }}
            style={({ pressed }) => [
              styles.tabItem,
              selected && styles.tabItemActive,
              pressed && styles.tabItemPressed,
            ]}>
            <Text style={[styles.tabLabel, selected && styles.tabLabelActive]}>
              {item.label}
            </Text>
            {selected ? <View style={styles.activeIndicator} /> : null}
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  header: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: spacing.md,
    paddingBottom: spacing.xs,
  },
  headerRight: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  userInfo: { alignItems: 'flex-end', gap: 1 },
  userName: { color: palette.ink, fontSize: 13, fontWeight: '700', textAlign: 'right' },
  userEmail: { color: palette.inkMuted, fontSize: 11, textAlign: 'right' },
  miniLabel: { color: palette.inkMuted, fontSize: 11, fontWeight: '700', letterSpacing: 0.8 },
  switcherCard: { padding: spacing.md, gap: spacing.sm },
  contextBar: {
    paddingVertical: spacing.xs,
  },
  contextInfo: { gap: 1 },
  contextTitle: { color: palette.ink, fontSize: 16, fontWeight: '800' },
  contextLabel: { color: palette.inkMuted, fontSize: 12, fontWeight: '500' },
  tabNavContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    borderBottomWidth: 1,
    borderBottomColor: palette.line,
    gap: spacing.xs,
    paddingBottom: 0,
  },
  tabItem: {
    position: 'relative',
    paddingVertical: spacing.sm + 2,
    paddingHorizontal: spacing.md,
    borderRadius: radius.sm,
    backgroundColor: 'transparent',
  },
  tabItemActive: {
    backgroundColor: 'transparent',
  },
  tabItemPressed: {
    backgroundColor: '#F1F5F9',
  },
  tabLabel: {
    color: '#475569',
    fontSize: 14,
    fontWeight: '500',
  },
  tabLabelActive: {
    color: '#1E3A8A',
    fontWeight: '600',
  },
  activeIndicator: {
    position: 'absolute',
    bottom: -1,
    left: spacing.md,
    right: spacing.md,
    height: 2,
    backgroundColor: '#1E3A8A',
    borderRadius: 1,
  },
});
