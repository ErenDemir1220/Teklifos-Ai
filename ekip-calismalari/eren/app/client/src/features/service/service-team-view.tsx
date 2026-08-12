import { useCallback, useEffect, useState } from 'react';
import { Platform, Share } from 'react-native';

import { api, ApiError } from '@/api/client';
import type {
  Account,
  TeamInvitation,
  TeamInvitationSummary,
  TeamMember,
  Workspace,
} from '@/api/types';
import { Notice } from '@/ui/components';

import { TeamSection, type TeamConfirmation } from '../campaign/team-section';

type EditableRole = 'editor' | 'viewer';

export function ServiceTeamView({
  token,
  account,
  workspace,
  onRefreshAccount,
}: {
  token: string;
  account: Account;
  workspace: Workspace;
  onRefreshAccount(): Promise<Account | null>;
}) {
  const [members, setMembers] = useState<TeamMember[]>([]);
  const [invitations, setInvitations] = useState<TeamInvitationSummary[]>([]);
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState<EditableRole>('viewer');
  const [createdInvitation, setCreatedInvitation] = useState<TeamInvitation | null>(null);
  const [shareFeedback, setShareFeedback] = useState<string | null>(null);
  const [teamConfirmation, setTeamConfirmation] = useState<TeamConfirmation | null>(null);
  const [cancelInvitationConfirmation, setCancelInvitationConfirmation] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [nextMembers, nextInvitations] = await Promise.all([
        api.team(token, workspace.id),
        workspace.role === 'admin'
          ? api.pendingTeamInvitations(token, workspace.id)
          : Promise.resolve([] as TeamInvitationSummary[]),
      ]);
      setMembers(nextMembers);
      setInvitations(nextInvitations);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Ekip bilgileri alınamadı.');
    } finally {
      setLoading(false);
    }
  }, [token, workspace.id, workspace.role]);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      await Promise.resolve();
      if (!cancelled) await load();
    })();
    return () => {
      cancelled = true;
    };
  }, [load]);

  async function run(action: () => Promise<void>) {
    if (loading) return;
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      await action();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Ekip işlemi tamamlanamadı.');
    } finally {
      setLoading(false);
    }
  }

  function createInvitation() {
    const email = inviteEmail.trim().toLowerCase();
    if (!email.includes('@')) {
      setError('Davet için geçerli bir e-posta adresi gir.');
      return;
    }
    void run(async () => {
      const invitation = await api.inviteTeamMember(token, account.id, workspace.id, {
        email,
        role: inviteRole,
      });
      setCreatedInvitation(invitation);
      setInviteEmail('');
      setInvitations(await api.pendingTeamInvitations(token, workspace.id));
      setSuccess(`${invitation.email} için ekip daveti oluşturuldu.`);
    });
  }

  async function shareInvitation() {
    if (!createdInvitation) return;
    setShareFeedback(null);
    try {
      await Share.share({
        title: `${workspace.name} ekip daveti`,
        message: createdInvitation.invite_link,
        url: createdInvitation.invite_link,
      });
    } catch {
      if (Platform.OS === 'web' && typeof navigator !== 'undefined' && navigator.clipboard) {
        try {
          await navigator.clipboard.writeText(createdInvitation.invite_link);
          setShareFeedback('Davet bağlantısı panoya kopyalandı.');
          return;
        } catch {
          // Seçilebilir bağlantı son geri dönüş yoludur.
        }
      }
      setShareFeedback('Bağlantıyı seçip kopyalayabilirsin.');
    }
  }

  function changeRole(member: TeamMember, role: EditableRole) {
    void run(async () => {
      const updated = await api.updateTeamMemberRole(token, workspace.id, member.user_id, role);
      setMembers((current) => current.map((item) => item.user_id === updated.user_id ? updated : item));
      setSuccess(`${member.display_name} rolü güncellendi.`);
    });
  }

  function removeMember(member: TeamMember) {
    void run(async () => {
      await api.removeTeamMember(token, workspace.id, member.user_id);
      setMembers((current) => current.filter((item) => item.user_id !== member.user_id));
      setTeamConfirmation(null);
      setSuccess(`${member.display_name} ekipten çıkarıldı.`);
    });
  }

  function transferAdmin(member: TeamMember) {
    void run(async () => {
      setMembers(await api.transferTeamAdmin(token, workspace.id, member.user_id));
      setTeamConfirmation(null);
      await onRefreshAccount();
      setSuccess(`Yöneticilik ${member.display_name} kullanıcısına devredildi.`);
    });
  }

  function cancelInvitation(invitation: TeamInvitationSummary) {
    void run(async () => {
      await api.cancelTeamInvitation(token, workspace.id, invitation.id);
      setInvitations((current) => current.filter((item) => item.id !== invitation.id));
      setCancelInvitationConfirmation(null);
      if (createdInvitation?.id === invitation.id) setCreatedInvitation(null);
      setSuccess(`${invitation.email} daveti iptal edildi.`);
    });
  }

  return (
    <>
      {error ? <Notice kind="danger">{error}</Notice> : null}
      {success ? <Notice kind="success">{success}</Notice> : null}
      <TeamSection
        teamMembers={members}
        pendingInvitations={invitations}
        currentUserId={account.id}
        isAdmin={workspace.role === 'admin'}
        subscriptionActive={workspace.subscription_status === 'active'}
        loading={loading}
        disabled={loading}
        teamConfirmation={teamConfirmation}
        cancelInvitationConfirmation={cancelInvitationConfirmation}
        inviteEmail={inviteEmail}
        inviteRole={inviteRole}
        createdInvitation={createdInvitation}
        invitationShareFeedback={shareFeedback}
        onInviteEmailChange={setInviteEmail}
        onInviteRoleChange={setInviteRole}
        onCreateInvitation={createInvitation}
        onShareInvitation={() => void shareInvitation()}
        onChangeMemberRole={changeRole}
        onRequestTeamConfirmation={setTeamConfirmation}
        onCancelTeamConfirmation={() => setTeamConfirmation(null)}
        onRemoveMember={removeMember}
        onTransferAdmin={transferAdmin}
        onRequestCancelInvitation={setCancelInvitationConfirmation}
        onCancelInvitationConfirmation={() => setCancelInvitationConfirmation(null)}
        onCancelInvitation={cancelInvitation}
      />
    </>
  );
}
