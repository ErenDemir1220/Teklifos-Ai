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
        <View>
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
    <Card>
      <Text style={styles.miniLabel}>AKTİF İŞLETME</Text>
      <ActionRow>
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
    <View style={styles.hero}>
      <View style={styles.heroCopy}>
        <Text style={styles.eyebrow}>AKTİF TEKNİK SERVİS</Text>
        <Text style={styles.title}>{workspace.name}</Text>
        <Text style={styles.description}>
          Müşteri taleplerini, servis işlerini ve ekip erişimini tek işletme alanından yönet.
        </Text>
      </View>
      <View style={styles.badges}>
        <StatusBadge tone="success">{roleLabels[workspace.role]}</StatusBadge>
        <StatusBadge tone="warning">{workspace.plan_code.toUpperCase()} PLAN</StatusBadge>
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
    gap: spacing.lg,
  },
  headerRight: { flexDirection: 'row', alignItems: 'center', gap: spacing.lg },
  userName: { color: palette.ink, fontSize: 14, fontWeight: '900', textAlign: 'right' },
  userEmail: { color: palette.inkMuted, fontSize: 11, textAlign: 'right' },
  miniLabel: { color: palette.inkMuted, fontSize: 11, fontWeight: '900', letterSpacing: 1.2 },
  hero: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: spacing.xl,
    padding: spacing.xl,
    borderRadius: radius.lg,
    backgroundColor: palette.primaryDark,
  },
  heroCopy: { flex: 1, minWidth: 240, gap: spacing.sm },
  eyebrow: { color: palette.accent, fontSize: 11, fontWeight: '900', letterSpacing: 1.4 },
  title: { color: palette.white, fontSize: 30, fontWeight: '900' },
  description: { color: palette.primarySoft, fontSize: 14, lineHeight: 21, maxWidth: 650 },
  badges: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  navigation: {
    padding: spacing.sm,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.md,
    backgroundColor: palette.surfaceStrong,
  },
});
