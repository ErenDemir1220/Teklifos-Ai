import { useCallback, useEffect, useRef, useState } from 'react';

import { api, ApiError } from '@/api/client';
import type {
  ProductAnalysis,
  ProductImageVersion,
} from '@/api/types';

interface ProductAnalysisDataOptions {
  token: string | null;
  workspaceId: string | null;
  productId: string | null;
}

export function useProductAnalysisData({
  token,
  workspaceId,
  productId,
}: ProductAnalysisDataOptions) {
  const [currentImageVersion, setCurrentImageVersion] = useState<ProductImageVersion | null>(null);
  const [productAnalysis, setProductAnalysis] = useState<ProductAnalysis | null>(null);
  const [productAnalysisHistory, setProductAnalysisHistory] = useState<ProductAnalysis[]>([]);
  const [imageVersionsLoadError, setImageVersionsLoadError] = useState<string | null>(null);
  const [analysisHistoryLoadError, setAnalysisHistoryLoadError] = useState<string | null>(null);
  const requestGeneration = useRef(0);

  const reload = useCallback(async () => {
    const generation = ++requestGeneration.current;
    if (!token || !workspaceId || !productId) {
      setCurrentImageVersion(null);
      setProductAnalysis(null);
      setProductAnalysisHistory([]);
      setImageVersionsLoadError(null);
      setAnalysisHistoryLoadError(null);
      return;
    }

    setImageVersionsLoadError(null);
    setAnalysisHistoryLoadError(null);
    const [versionsResult, analysesResult] = await Promise.allSettled([
      api.productImageVersions(token, workspaceId, productId),
      api.productAnalyses(token, workspaceId, productId, 10, 0),
    ]);
    if (generation !== requestGeneration.current) return;

    if (versionsResult.status === 'fulfilled') {
      setCurrentImageVersion(
        versionsResult.value.find((item) => item.is_current) ?? null,
      );
    } else {
      setCurrentImageVersion(null);
      setImageVersionsLoadError(
        versionsResult.reason instanceof ApiError
          ? versionsResult.reason.message
          : 'Görsel sürümleri alınamadı.',
      );
    }

    if (analysesResult.status === 'fulfilled') {
      setProductAnalysisHistory(analysesResult.value);
      setProductAnalysis(analysesResult.value[0] ?? null);
    } else {
      setProductAnalysis(null);
      setProductAnalysisHistory([]);
      setAnalysisHistoryLoadError(
        analysesResult.reason instanceof ApiError
          ? analysesResult.reason.message
          : 'Analiz geçmişi alınamadı.',
      );
    }
  }, [productId, token, workspaceId]);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      await Promise.resolve();
      if (!cancelled) await reload();
    };
    void load();
    return () => {
      cancelled = true;
      requestGeneration.current += 1;
    };
  }, [reload]);

  const recordImageVersion = useCallback((version: ProductImageVersion) => {
    requestGeneration.current += 1;
    setCurrentImageVersion(version);
    setProductAnalysis(null);
    setProductAnalysisHistory((current) => current.map((analysis) => ({
      ...analysis,
      image_is_current: analysis.image_version_id === version.id,
    })));
    setImageVersionsLoadError(null);
    setAnalysisHistoryLoadError(null);
  }, []);

  const recordAnalysis = useCallback((analysis: ProductAnalysis) => {
    setProductAnalysis(analysis);
    setProductAnalysisHistory((current) => [
      analysis,
      ...current.filter(
        (item) => item.analysis_run_id !== analysis.analysis_run_id,
      ),
    ].slice(0, 10));
    setAnalysisHistoryLoadError(null);
  }, []);

  return {
    currentImageVersion,
    productAnalysis,
    productAnalysisHistory,
    imageVersionsLoadError,
    analysisHistoryLoadError,
    reload,
    recordImageVersion,
    recordAnalysis,
    selectAnalysis: setProductAnalysis,
  };
}
