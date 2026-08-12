import { useCallback, useRef, useState } from 'react';

export type InteractionState = 'idle' | 'refresh' | 'mutation';

interface RefValue<T> {
  current: T;
}

interface UseWorkspaceMutationOptions {
  workspaceId: string | null;
  activeWorkspaceIdRef: RefValue<string | null>;
  hydratedWorkspaceIdRef: RefValue<string | null>;
  workspaceRequestGeneration: RefValue<number>;
}

export function useWorkspaceMutation({
  workspaceId,
  activeWorkspaceIdRef,
  hydratedWorkspaceIdRef,
  workspaceRequestGeneration,
}: UseWorkspaceMutationOptions) {
  const [loading, setLoading] = useState(false);
  const interactionStateRef = useRef<InteractionState>('idle');

  const runMutation = useCallback(async (
    operation: () => Promise<void>,
  ): Promise<boolean> => {
    if (interactionStateRef.current !== 'idle') return false;
    interactionStateRef.current = 'mutation';
    setLoading(true);
    try {
      await operation();
      return true;
    } finally {
      if (interactionStateRef.current === 'mutation') {
        interactionStateRef.current = 'idle';
        setLoading(false);
      }
    }
  }, []);

  const runWorkspaceMutation = useCallback(async (
    operation: () => Promise<void>,
  ): Promise<boolean> => {
    const targetWorkspaceId = workspaceId;
    if (!targetWorkspaceId || hydratedWorkspaceIdRef.current !== targetWorkspaceId) return false;
    return runMutation(async () => {
      if (
        activeWorkspaceIdRef.current !== targetWorkspaceId
        || hydratedWorkspaceIdRef.current !== targetWorkspaceId
      ) return;
      workspaceRequestGeneration.current += 1;
      await operation();
    });
  }, [
    activeWorkspaceIdRef,
    hydratedWorkspaceIdRef,
    runMutation,
    workspaceId,
    workspaceRequestGeneration,
  ]);

  return {
    interactionStateRef,
    loading,
    runMutation,
    runWorkspaceMutation,
  };
}
