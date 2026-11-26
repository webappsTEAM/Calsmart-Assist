import { useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';
import type { MessageAttachment, UploadedDocument } from '../types';

export type AttachmentLike = UploadedDocument | MessageAttachment;

const RENDERABLE_IMAGE_EXTENSIONS = new Set(['.png', '.jpg', '.jpeg', '.webp']);
const RENDERABLE_IMAGE_MIMES = new Set(['image/png', 'image/jpeg', 'image/jpg', 'image/webp']);

export function getAttachmentExtension(att: Partial<AttachmentLike> | null | undefined): string {
  if (!att) return '';
  if (att.file_extension) return att.file_extension.toLowerCase();
  const name = att.original_filename || '';
  const idx = name.lastIndexOf('.');
  return idx >= 0 ? name.slice(idx).toLowerCase() : '';
}

export function isImageAttachment(att: Partial<AttachmentLike> | null | undefined): boolean {
  if (!att) return false;
  const ext = getAttachmentExtension(att);
  const mime = (att.file_type || '').toLowerCase();
  if (ext && RENDERABLE_IMAGE_EXTENSIONS.has(ext)) return true;
  if (mime && RENDERABLE_IMAGE_MIMES.has(mime)) return true;
  if (att.is_image && (!ext || RENDERABLE_IMAGE_EXTENSIONS.has(ext))) return true;
  return false;
}

export function isPdfAttachment(att: Partial<AttachmentLike> | null | undefined): boolean {
  if (!att) return false;
  const ext = getAttachmentExtension(att);
  const mime = (att.file_type || '').toLowerCase();
  return ext === '.pdf' || mime === 'application/pdf';
}

export function normalizeAttachmentToDocument(att: AttachmentLike): UploadedDocument {
  const ext = getAttachmentExtension(att);
  return {
    id: att.id,
    original_filename: att.original_filename,
    file_type: att.file_type || (isPdfAttachment(att) ? 'application/pdf' : 'application/octet-stream'),
    file_extension: ext,
    file_size: att.file_size ?? 0,
    file_size_formatted: att.file_size_formatted || (att.file_size ? formatBytes(att.file_size) : 'File'),
    is_image: isImageAttachment(att),
    validation_status: att.validation_status || 'valid',
    processing_status: att.processing_status || 'ready',
    text_summary: att.text_summary || '',
    extracted_text: att.extracted_text || '',
    error_message: 'error_message' in att ? att.error_message : undefined,
    created_at: att.created_at || new Date().toISOString(),
    processed_at: 'processed_at' in att ? att.processed_at : undefined,
    download_url: att.download_url,
  };
}

export function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// Session-scoped binary cache avoids redundant downloads of the same PDF/image while allowing
// each component to manage and revoke its own temporary Object URL lifecycle safely.
const MAX_CACHED_BLOBS = 24;
const blobCache = new Map<string, { blob: Blob; contentType: string }>();

function cacheBlob(key: string, value: { blob: Blob; contentType: string }) {
  if (blobCache.has(key)) {
    blobCache.delete(key);
  } else if (blobCache.size >= MAX_CACHED_BLOBS) {
    const oldestKey = blobCache.keys().next().value;
    if (oldestKey) blobCache.delete(oldestKey);
  }
  blobCache.set(key, value);
}

export function clearAttachmentMediaCache() {
  blobCache.clear();
}

export async function loadAuthenticatedBlobCached(
  downloadUrl: string,
  options?: { signal?: AbortSignal; forceRefresh?: boolean; timeoutMs?: number }
): Promise<{ blob: Blob; contentType: string }> {
  const cacheKey = api.resolveBackendUrl(downloadUrl);
  if (!cacheKey) {
    const err: any = new Error('Attachment download URL is missing.');
    err.code = 'MISSING_URL';
    throw err;
  }

  if (!options?.forceRefresh && blobCache.has(cacheKey)) {
    return blobCache.get(cacheKey)!;
  }

  const fetched = await api.fetchAuthenticatedFile(downloadUrl, {
    signal: options?.signal,
    timeoutMs: options?.timeoutMs,
  });
  cacheBlob(cacheKey, fetched);
  return fetched;
}

export interface UseAuthenticatedBlobResult {
  objectUrl: string | null;
  blob: Blob | null;
  contentType: string;
  loading: boolean;
  error: string | null;
  errorCode: string | null;
  retry: () => void;
}

export function useAuthenticatedBlobUrl(
  downloadUrl?: string,
  enabled: boolean = true
): UseAuthenticatedBlobResult {
  const [objectUrl, setObjectUrl] = useState<string | null>(null);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [contentType, setContentType] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);
  const [retryNonce, setRetryNonce] = useState<number>(0);

  const retry = useCallback(() => {
    setRetryNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    if (!enabled || !downloadUrl) {
      setObjectUrl(null);
      setBlob(null);
      setError(enabled && !downloadUrl ? 'Missing attachment URL.' : null);
      setErrorCode(enabled && !downloadUrl ? 'MISSING_URL' : null);
      setLoading(false);
      return;
    }

    const abortController = new AbortController();
    let createdUrl: string | null = null;
    let cancelled = false;

    const load = async () => {
      setLoading(true);
      setError(null);
      setErrorCode(null);

      try {
        const res = await loadAuthenticatedBlobCached(downloadUrl, {
          signal: abortController.signal,
          forceRefresh: retryNonce > 0,
        });
        if (cancelled) return;
        createdUrl = URL.createObjectURL(res.blob);
        setBlob(res.blob);
        setContentType(res.contentType);
        setObjectUrl(createdUrl);
      } catch (err: any) {
        if (cancelled || err?.code === 'ABORTED') return;
        setObjectUrl(null);
        setBlob(null);
        setError(err?.message || 'Unable to load file preview.');
        setErrorCode(err?.code || 'LOAD_ERROR');
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    load();

    return () => {
      cancelled = true;
      abortController.abort();
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [downloadUrl, enabled, retryNonce]);

  return { objectUrl, blob, contentType, loading, error, errorCode, retry };
}

