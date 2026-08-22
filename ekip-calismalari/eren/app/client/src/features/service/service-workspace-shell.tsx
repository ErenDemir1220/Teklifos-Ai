import { StyleSheet, Text, View } from 'react-native';

import type { Account, Workspace } from '@/api/types';
import {
  ActionRow,
  Brand,
  Button,
  Card,
  SegmentedControl,
  StatusBadge,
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
        <Text style={styles.contextLabel}>AKTİF İŞLETME</Text>
        <Text style={styles.contextTitle}>{workspace.name}</Text>
      </View>
      <View style={styles.badges}>
        <StatusBadge tone="primary">{roleLabels[workspace.role]}</StatusBadge>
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
    <SegmentedControl
      value={activeView}
      options={navigationItems}
      disabled={disabled}
      onChange={onChange}
      style={styles.navigation}
    />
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
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: spacing.md,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: palette.line,
    backgroundColor: palette.surface,
  },
  contextInfo: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  contextLabel: { color: palette.inkMuted, fontSize: 11, fontWeight: '700', letterSpacing: 0.8 },
  contextTitle: { color: palette.ink, fontSize: 15, fontWeight: '800' },
  badges: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  navigation: {
    padding: spacing.xs,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.sm,
    backgroundColor: palette.surface,
  },
});
