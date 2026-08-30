/**
 * API client.
 *
 * Holds the session token and turns non-2xx responses into typed errors the
 * screens can branch on — chiefly InsufficientCoinsError, which is what opens
 * the paywall.
 */

import type {
  ChatHistory,
  ChatSendResult,
  Character,
  CoinPack,
  Episode,
  FeedItem,
  Me,
  Reward,
  Series,
  SeriesDetail,
} from './types';

const BASE_URL = (process.env.EXPO_PUBLIC_API_URL ?? 'http://10.0.2.2:8000').replace(/\/$/, '');

export class ApiError extends Error {
  constructor(readonly status: number, message: string, readonly body?: unknown) {
    super(message);
    this.name = 'ApiError';
  }
}

export class InsufficientCoinsError extends ApiError {
  constructor(readonly needed: number, readonly balance: number, body?: unknown) {
    super(402, 'Not enough coins', body);
    this.name = 'InsufficientCoinsError';
  }
}

export class UnauthorizedError extends ApiError {
  constructor() {
    super(401, 'Session expired');
    this.name = 'UnauthorizedError';
  }
}

let token: string | null = null;
let onUnauthorized: (() => void) | null = null;

export function setToken(next: string | null) {
  token = next;
}

/** Registered by the session provider so an expired token re-authenticates. */
export function setUnauthorizedHandler(handler: (() => void) | null) {
  onUnauthorized = handler;
}

type RequestOptions = { method?: string; body?: unknown; signal?: AbortSignal };

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal } = options;

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method,
      signal,
      headers: {
        Accept: 'application/json',
        ...(body ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch (error) {
    if ((error as Error)?.name === 'AbortError') throw error;
    throw new ApiError(0, 'No connection. Check your network and try again.');
  }

  if (response.status === 204) return undefined as T;

  const raw = await response.text();
  const parsed = raw ? safeParse(raw) : undefined;

  if (response.ok) return parsed as T;

  if (response.status === 401) {
    onUnauthorized?.();
    throw new UnauthorizedError();
  }

  const detail = (parsed as { detail?: unknown })?.detail;

  if (response.status === 402 && detail && typeof detail === 'object') {
    const info = detail as { needed?: number; balance?: number };
    throw new InsufficientCoinsError(info.needed ?? 0, info.balance ?? 0, parsed);
  }

  throw new ApiError(response.status, messageFrom(detail) ?? 'Something went wrong.', parsed);
}

function safeParse(raw: string): unknown {
  try {
    return JSON.parse(raw);
  } catch {
    return raw;
  }
}

function messageFrom(detail: unknown): string | null {
  if (typeof detail === 'string') return detail;
  // FastAPI validation errors arrive as a list of issue objects.
  if (Array.isArray(detail) && typeof detail[0]?.msg === 'string') return detail[0].msg;
  return null;
}

export const api = {
  authDevice: (deviceId: string) =>
    request<{ token: string; user: Me }>('/v1/auth/device', {
      method: 'POST',
      body: { device_id: deviceId },
    }),

  me: () => request<Me>('/v1/me'),
  confirmAge: () => request<Me>('/v1/me/age-confirm', { method: 'POST' }),
  deleteAccount: () => request<void>('/v1/me', { method: 'DELETE' }),

  feed: () => request<FeedItem[]>('/v1/catalog/feed'),
  seriesList: () => request<Series[]>('/v1/catalog/series'),
  series: (slug: string) => request<SeriesDetail>(`/v1/catalog/series/${slug}`),
  unlock: (episodeId: number) =>
    request<{ episode: Episode; coins: number }>(`/v1/episodes/${episodeId}/unlock`, {
      method: 'POST',
    }),

  characters: () => request<Character[]>('/v1/characters'),
  chatHistory: (key: string) => request<ChatHistory>(`/v1/chat/${key}`),
  chatSend: (key: string, message: string, signal?: AbortSignal) =>
    request<ChatSendResult>(`/v1/chat/${key}`, { method: 'POST', body: { message }, signal }),
  chatReset: (key: string) => request<void>(`/v1/chat/${key}`, { method: 'DELETE' }),

  packs: () => request<CoinPack[]>('/v1/store/packs'),
  redeemPurchase: (productId: string, purchaseToken: string) =>
    request<{ coins: number; coins_granted: number; already_processed: boolean }>(
      '/v1/store/purchase',
      { method: 'POST', body: { product_id: productId, purchase_token: purchaseToken } },
    ),

  claimDaily: () => request<Reward>('/v1/rewards/daily', { method: 'POST' }),
  claimAdReward: () => request<Reward>('/v1/rewards/ad', { method: 'POST' }),

  report: (kind: 'chat' | 'episode', target: string, reason: string, detail = '') =>
    request<{ received: boolean }>('/v1/reports', {
      method: 'POST',
      body: { kind, target, reason, detail },
    }),
};

/**
 * Resolve a media URL from the API.
 *
 * The server returns absolute URLs once MEDIA_BASE_URL points at a CDN, but
 * falls back to paths under its own /static mount before then. Those arrive
 * relative and have to be joined to the API host or the image silently fails.
 */
export function mediaUrl(url: string | null | undefined): string | undefined {
  if (!url) return undefined;
  if (/^https?:\/\//.test(url)) return url;
  return `${BASE_URL}${url.startsWith('/') ? '' : '/'}${url}`;
}

export { BASE_URL };
