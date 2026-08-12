import { request } from './http-client';
import {
  createIdempotencyScope,
  idempotentMutation,
  mutationOperation,
} from './idempotency';
import type {
  TeamInvitation,
  TeamInvitationSummary,
  TeamMember,
} from './types';

const invitationMutationScope = createIdempotencyScope<TeamInvitation>();

export const teamApi = {
  team(token: string, workspaceId: string) {
    return request<TeamMember[]>('/api/v1/team', {}, { token, workspaceId });
  },

  pendingTeamInvitations(token: string, workspaceId: string) {
    return request<TeamInvitationSummary[]>(
      '/api/v1/team/invitations',
      {},
      { token, workspaceId },
    );
  },

  cancelTeamInvitation(token: string, workspaceId: string, invitationId: string) {
    return request<null>(
      `/api/v1/team/invitations/${encodeURIComponent(invitationId)}`,
      { method: 'DELETE' },
      { token, workspaceId },
    );
  },

  updateTeamMemberRole(
    token: string,
    workspaceId: string,
    userId: string,
    role: 'editor' | 'viewer',
  ) {
    return request<TeamMember>(
      `/api/v1/team/members/${encodeURIComponent(userId)}`,
      { method: 'PATCH', body: JSON.stringify({ role }) },
      { token, workspaceId },
    );
  },

  removeTeamMember(token: string, workspaceId: string, userId: string) {
    return request<null>(
      `/api/v1/team/members/${encodeURIComponent(userId)}`,
      { method: 'DELETE' },
      { token, workspaceId },
    );
  },

  transferTeamAdmin(token: string, workspaceId: string, newAdminUserId: string) {
    return request<TeamMember[]>(
      '/api/v1/team/admin-transfer',
      { method: 'POST', body: JSON.stringify({ new_admin_user_id: newAdminUserId }) },
      { token, workspaceId },
    );
  },

  inviteTeamMember(
    token: string,
    actorId: string,
    workspaceId: string,
    payload: { email: string; role: 'editor' | 'viewer' },
  ) {
    const operation = mutationOperation('team-invitation', actorId, workspaceId, payload);
    return idempotentMutation(operation, invitationMutationScope, (idempotencyKey) =>
      request<TeamInvitation>(
        '/api/v1/team/invitations',
        {
          method: 'POST',
          headers: { 'Idempotency-Key': idempotencyKey },
          body: JSON.stringify(payload),
        },
        { token, workspaceId },
      ));
  },

  acceptInvitation(token: string, inviteToken: string) {
    return request<TeamMember>(
      '/api/v1/team/invitations/accept',
      { method: 'POST', body: JSON.stringify({ token: inviteToken }) },
      { token },
    );
  },
};
