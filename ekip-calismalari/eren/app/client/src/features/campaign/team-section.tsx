import { Text, View } from 'react-native';

import type {
  TeamInvitation,
  TeamInvitationSummary,
  TeamMember,
} from '@/api/types';
import {
  Button,
  Card,
  ConfirmActionPanel,
  EmptyState,
  Field,
  Notice,
  SectionTitle,
  SegmentedControl,
  StatusBadge,
} from '@/ui/components';

import { styles } from './campaign-workspace.styles';
import { roleLabel, shortDate } from './campaign-workspace-utils';

export type TeamConfirmation = { userId: string; action: 'remove' | 'transfer' };

type EditableRole = 'editor' | 'viewer';

const teamRoleOptions = [
  { value: 'editor', label: 'Düzenleyici' },
  { value: 'viewer', label: 'Görüntüleyici' },
] as const;

interface TeamSectionProps {
  teamMembers: TeamMember[];
  pendingInvitations: TeamInvitationSummary[];
  currentUserId: string;
  isAdmin: boolean;
  subscriptionActive: boolean;
  loading: boolean;
  disabled: boolean;
  teamConfirmation: TeamConfirmation | null;
  cancelInvitationConfirmation: string | null;
  inviteEmail: string;
  inviteRole: EditableRole;
  createdInvitation: TeamInvitation | null;
  invitationShareFeedback: string | null;
  onInviteEmailChange(value: string): void;
  onInviteRoleChange(value: EditableRole): void;
  onCreateInvitation(): void;
  onShareInvitation(): void;
  onChangeMemberRole(member: TeamMember, role: EditableRole): void;
  onRequestTeamConfirmation(value: TeamConfirmation): void;
  onCancelTeamConfirmation(): void;
  onRemoveMember(member: TeamMember): void;
  onTransferAdmin(member: TeamMember): void;
  onRequestCancelInvitation(invitationId: string): void;
  onCancelInvitationConfirmation(): void;
  onCancelInvitation(invitation: TeamInvitationSummary): void;
}

export function TeamSection({
  teamMembers,
  pendingInvitations,
  currentUserId,
  isAdmin,
  subscriptionActive,
  loading,
  disabled,
  teamConfirmation,
  cancelInvitationConfirmation,
  inviteEmail,
  inviteRole,
  createdInvitation,
  invitationShareFeedback,
  onInviteEmailChange,
  onInviteRoleChange,
  onCreateInvitation,
  onShareInvitation,
  onChangeMemberRole,
  onRequestTeamConfirmation,
  onCancelTeamConfirmation,
  onRemoveMember,
  onTransferAdmin,
  onRequestCancelInvitation,
  onCancelInvitationConfirmation,
  onCancelInvitation,
}: TeamSectionProps) {
  return (
    <Card>
      <SectionTitle
        eyebrow="EKİP HAVUZU"
        title="İşletmeyi birlikte takip edin"
        description="Üyeler aynı müşteri ve servis kayıtlarını görür; düzenleme yetkisini yönetici belirler."
      />
      <View style={styles.teamList}>
        {teamMembers.map((member) => (
          <View key={member.user_id} style={styles.teamRow}>
            <View style={styles.teamSummary}>
              <View style={styles.teamIdentity}>
                <View style={styles.teamNameRow}>
                  <Text style={styles.teamName}>{member.display_name}</Text>
                  {member.user_id === currentUserId ? (
                    <StatusBadge tone="success">SEN</StatusBadge>
                  ) : null}
                </View>
                <Text style={styles.teamEmail}>{member.email}</Text>
              </View>
              <StatusBadge tone="neutral">{roleLabel(member.role)}</StatusBadge>
            </View>
            {isAdmin && member.role !== 'admin' ? (
              <View style={styles.teamControls}>
                <View style={styles.teamRoleControls}>
                  <Text style={styles.teamControlLabel}>ROL</Text>
                  <SegmentedControl<EditableRole>
                    value={member.role}
                    options={teamRoleOptions}
                    disabled={disabled}
                    onChange={(role) => onChangeMemberRole(member, role)}
                  />
                </View>
                <View style={styles.teamDangerControls}>
                  <Button
                    title="Ekipten çıkar"
                    onPress={() =>
                      onRequestTeamConfirmation({ userId: member.user_id, action: 'remove' })
                    }
                    disabled={disabled}
                    variant="danger"
                    compact
                  />
                  <Button
                    title="Yönetici yap"
                    onPress={() =>
                      onRequestTeamConfirmation({ userId: member.user_id, action: 'transfer' })
                    }
                    disabled={disabled || !subscriptionActive}
                    variant="ghost"
                    compact
                  />
                </View>
              </View>
            ) : null}
            {teamConfirmation?.userId === member.user_id &&
            teamConfirmation.action === 'remove' ? (
              <ConfirmActionPanel
                message={`${member.display_name} işletme havuzuna erişimini kaybedecek. Müşteri ve servis kayıtları işletmede kalır.`}
                confirmTitle="Çıkarmayı onayla"
                onConfirm={() => onRemoveMember(member)}
                onCancel={onCancelTeamConfirmation}
                loading={loading}
                disabled={disabled}
                style={styles.teamConfirmationBox}
              />
            ) : null}
            {teamConfirmation?.userId === member.user_id &&
            teamConfirmation.action === 'transfer' ? (
              <ConfirmActionPanel
                message={`Yöneticilik ${member.display_name} kullanıcısına devredilecek. Sen düzenleyici olacaksın ve yönetici işlemlerine erişimin kalkacak.`}
                confirmTitle="Devri onayla"
                onConfirm={() => onTransferAdmin(member)}
                onCancel={onCancelTeamConfirmation}
                loading={loading}
                disabled={disabled}
                style={styles.teamConfirmationBox}
              />
            ) : null}
          </View>
        ))}
      </View>

      {isAdmin && !subscriptionActive ? (
        <Notice>
          Yöneticilik devri için işletme doğrulamalarının tamamlanmış ve planın aktif olması
          gerekir.
        </Notice>
      ) : null}

      {isAdmin ? (
        <View style={styles.invitationBox}>
          <View style={styles.pendingInvitationHeader}>
            <View>
              <Text style={styles.reasonTitle}>Bekleyen davetler</Text>
              <Text style={styles.helperText}>Süresi dolmamış ve henüz kabul edilmemiş davetler.</Text>
            </View>
            <StatusBadge tone="info">{pendingInvitations.length}</StatusBadge>
          </View>
          {pendingInvitations.length === 0 ? (
            <EmptyState message="Bekleyen ekip daveti yok." />
          ) : (
            <View style={styles.pendingInvitationList}>
              {pendingInvitations.map((invitation) => (
                <View key={invitation.id} style={styles.pendingInvitationRow}>
                  <View style={styles.pendingInvitationSummary}>
                    <View style={styles.teamIdentity}>
                      <Text style={styles.teamName}>{invitation.email}</Text>
                      <Text style={styles.teamEmail}>
                        {roleLabel(invitation.role)} · Son gün {shortDate(invitation.expires_at)}
                      </Text>
                    </View>
                    <Button
                      title="İptal et"
                      onPress={() => onRequestCancelInvitation(invitation.id)}
                      disabled={disabled}
                      variant="danger"
                      compact
                    />
                  </View>
                  {cancelInvitationConfirmation === invitation.id ? (
                    <ConfirmActionPanel
                      message="Bu bağlantı hemen geçersiz olacak ve daha sonra kabul edilemeyecek."
                      confirmTitle="Daveti iptal et"
                      onConfirm={() => onCancelInvitation(invitation)}
                      onCancel={onCancelInvitationConfirmation}
                      loading={loading}
                      disabled={disabled}
                      style={styles.teamConfirmationBox}
                    />
                  ) : null}
                </View>
              ))}
            </View>
          )}

          <View style={styles.invitationDivider} />
          <Text style={styles.reasonTitle}>Yeni ekip daveti</Text>
          <Field
            label="E-posta"
            accessibilityLabel="Davet edilecek ekip üyesinin e-posta adresi"
            value={inviteEmail}
            onChangeText={onInviteEmailChange}
            editable={!disabled}
            autoCapitalize="none"
            keyboardType="email-address"
            placeholder="ekip@isletme.com"
          />
          <SegmentedControl<EditableRole>
            value={inviteRole}
            options={teamRoleOptions}
            disabled={disabled}
            onChange={onInviteRoleChange}
          />
          <Button
            title="Daveti oluştur"
            onPress={onCreateInvitation}
            loading={loading}
            disabled={disabled || !inviteEmail.trim()}
          />
          {createdInvitation ? (
            <View style={styles.linkBox}>
              <Text style={styles.miniLabel}>DAVET BAĞLANTISI</Text>
              <Text
                accessibilityLabel="Ekip davet bağlantısı"
                selectable
                style={styles.publicLink}>
                {createdInvitation.invite_link}
              </Text>
              <Button
                title="Daveti paylaş"
                onPress={onShareInvitation}
                variant="secondary"
                compact
              />
              {invitationShareFeedback ? <Notice>{invitationShareFeedback}</Notice> : null}
            </View>
          ) : null}
        </View>
      ) : (
        <Notice>Yeni üye davetini yalnızca işletme yöneticisi oluşturabilir.</Notice>
      )}
    </Card>
  );
}
