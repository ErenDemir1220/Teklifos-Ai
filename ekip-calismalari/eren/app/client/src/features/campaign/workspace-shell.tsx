import { Text, View } from 'react-native';

import type { Account, AccountUsage, Workspace } from '@/api/types';
import {
  ActionRow,
  Brand,
  Button,
  Card,
  Metric,
  MetricGrid,
  SegmentedControl,
  StatusBadge,
} from '@/ui/components';

import { styles } from './campaign-workspace.styles';
import { roleLabel, type WorkspaceView } from './campaign-workspace-utils';

interface WorkspaceAccountHeaderProps {
  account: Account;
  disabled: boolean;
  onSignOut(): void;
}

export function WorkspaceAccountHeader({
  account,
  disabled,
  onSignOut,
}: WorkspaceAccountHeaderProps) {
  return (
    <View style={styles.header}>
      <Brand />
      <View style={styles.headerRight}>
        <View>
          <Text style={styles.userName}>{account.display_name}</Text>
          <Text style={styles.userEmail}>{account.email}</Text>
        </View>
        <Button
          title="Çıkış"
          onPress={onSignOut}
          disabled={disabled}
          variant="ghost"
          compact
        />
      </View>
    </View>
  );
}

interface WorkspaceSwitcherProps {
  account: Account;
  activeWorkspace: Workspace | null;
  activeWorkspaceId: string | null;
  disabled: boolean;
  onChange(workspaceId: string): void;
}

export function WorkspaceSwitcher({
  account,
  activeWorkspace,
  activeWorkspaceId,
  disabled,
  onChange,
}: WorkspaceSwitcherProps) {
  if (account.workspaces.length <= 1) return null;

  return (
    <Card>
      <Text style={styles.miniLabel}>AKTİF İŞLETME</Text>
      <ActionRow>
        {account.workspaces.map((item) => (
          <Button
            key={item.id}
            title={`${item.name} · ${
              item.id === activeWorkspaceId ? activeWorkspace?.role ?? item.role : item.role
            }`}
            onPress={() => onChange(item.id)}
            disabled={disabled}
            variant={item.id === activeWorkspaceId ? 'primary' : 'ghost'}
            compact
          />
        ))}
      </ActionRow>
    </Card>
  );
}

export function WorkspaceHero({ workspace }: { workspace: Workspace }) {
  return (
    <View style={styles.workspaceHero}>
      <View style={styles.workspaceHeroCopy}>
        <Text style={styles.workspaceEyebrow}>AKTİF İŞLETME</Text>
        <Text style={styles.workspaceTitle}>{workspace.name}</Text>
        <Text style={styles.workspaceDescription}>
          Ürünlerini, kampanya kararlarını ve ekibini tek işletme havuzundan yönet.
        </Text>
      </View>
      <View style={styles.workspaceHeroMeta}>
        <StatusBadge tone="success">{roleLabel(workspace.role)}</StatusBadge>
        <StatusBadge tone="warning">{workspace.plan_code.toUpperCase()} PLAN</StatusBadge>
      </View>
    </View>
  );
}

interface WorkspaceNavigationProps {
  activeView: WorkspaceView;
  disabled: boolean;
  teamCount: number;
  campaignCount: number;
  activityCount: number;
  showSystemStatus?: boolean;
  onChange(view: WorkspaceView): void;
}

const staticNavigationItems: { view: WorkspaceView; label: string }[] = [
  { view: 'showcase', label: 'Sistem durumu' },
  { view: 'campaign', label: 'Kampanya stüdyosu' },
];

export function WorkspaceNavigation({
  activeView,
  disabled,
  teamCount,
  campaignCount,
  activityCount,
  showSystemStatus = false,
  onChange,
}: WorkspaceNavigationProps) {
  const navigationItems: { view: WorkspaceView; label: string }[] = [
    ...(showSystemStatus ? staticNavigationItems : staticNavigationItems.slice(1)),
    { view: 'team', label: `Ekip (${teamCount})` },
    { view: 'history', label: `Geçmiş (${campaignCount})` },
    { view: 'activity', label: `Hareketler (${activityCount})` },
    { view: 'plans', label: 'Planlar' },
    { view: 'settings', label: 'Genel ayarlar' },
  ];

  return (
    <SegmentedControl
      value={activeView}
      options={navigationItems.map((item) => ({ value: item.view, label: item.label }))}
      disabled={disabled}
      onChange={onChange}
      style={styles.workspaceNav}
    />
  );
}

export function UsageMetrics({ usage }: { usage: AccountUsage }) {
  return (
    <MetricGrid>
      <Metric
        label="Kampanya hakkı"
        value={`${usage.campaign_recommendations.used}/${usage.campaign_recommendations.limit}`}
        accent
      />
      <Metric label="Ürün havuzu" value={`${usage.products.used}/${usage.products.limit}`} />
      <Metric
        label="Görsel analiz"
        value={`${usage.image_analyses.used}/${usage.image_analyses.limit}`}
      />
      <Metric
        label="Ekip"
        value={`${usage.team_members.used}/${usage.team_members.limit}`}
      />
    </MetricGrid>
  );
}
