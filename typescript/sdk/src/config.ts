/**
 * Client configuration and credential resolution.
 *
 * Explicit API keys or bearer tokens take precedence. With neither, check
 * `ZEISH_API_KEY`, then `~/.config/zeish.env` (`ZEISH_API_KEY=` or `API_KEY=`), then
 * `ZEISH_ACCESS_TOKEN`. The API URL comes from the option, then `ZEISH_API_URL`.
 */
import { readFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import * as spec from './spec.js';
import { VERSION } from './version.js';

export const DEFAULT_API_URL = spec.API_URL;

/** Exponential backoff with jitter for unary calls. */
export interface RetryPolicy {
  attempts: number;
  initialBackoffMs: number;
  maxBackoffMs: number;
}

export const DEFAULT_RETRY: RetryPolicy = {
  attempts: spec.RETRY_ATTEMPTS,
  initialBackoffMs: spec.RETRY_INITIAL_BACKOFF_MS,
  maxBackoffMs: spec.RETRY_MAX_BACKOFF_MS,
};

export interface ZeishOptions {
  /** API key (`zeish_live_...`). Defaults to the environment, see above. */
  apiKey?: string;
  /** A session bearer (`zeishctl login`) instead of an API key. */
  bearerToken?: string;
  /** API base URL. Default `https://api.zei.sh`. */
  apiUrl?: string;
  /** PEM CA bundle for a data plane served with a private certificate (dev fleets). */
  sandboxRpcCa?: string | Buffer;
  /** How long create()/get({wait})/clone() wait for a sandbox to become usable. Default 300000. */
  readyTimeoutMs?: number;
  /** Per-RPC deadline for unary control-plane calls. Default 60000. */
  requestTimeoutMs?: number;
  retry?: Partial<RetryPolicy>;
}

export interface ResolvedOptions {
  apiUrl: string;
  apiKey?: string;
  bearerToken?: string;
  sandboxRpcCa?: string | Buffer;
  readyTimeoutMs: number;
  requestTimeoutMs: number;
  retry: RetryPolicy;
}

export function resolveOptions(
  options: ZeishOptions = {},
  env: NodeJS.ProcessEnv = process.env
): ResolvedOptions {
  let { apiKey, bearerToken } = options;
  if (apiKey && bearerToken) throw new TypeError('Pass either apiKey or bearerToken, not both');
  if (!apiKey && !bearerToken) {
    apiKey = env[spec.ENV_API_KEY] || envFileKey();
    if (!apiKey) bearerToken = env[spec.ENV_ACCESS_TOKEN] || undefined;
  }
  if (!apiKey && !bearerToken) {
    throw new TypeError(
      'No Zeish credentials: pass apiKey or bearerToken, set ZEISH_API_KEY, ' +
        'or add ZEISH_API_KEY=... to ~/.config/zeish.env'
    );
  }
  let ca = options.sandboxRpcCa;
  const caPath = env[spec.ENV_SANDBOX_RPC_CA];
  if (ca === undefined && caPath) ca = readFileSync(caPath);
  const apiUrl = (options.apiUrl || env[spec.ENV_API_URL] || DEFAULT_API_URL).replace(/\/+$/, '');
  return {
    apiUrl,
    apiKey,
    bearerToken,
    sandboxRpcCa: ca,
    readyTimeoutMs: options.readyTimeoutMs ?? spec.READY_TIMEOUT_MS,
    requestTimeoutMs: options.requestTimeoutMs ?? spec.REQUEST_TIMEOUT_MS,
    retry: { ...DEFAULT_RETRY, ...options.retry },
  };
}

export function authHeaders(options: ResolvedOptions): Record<string, string> {
  const client = `typescript/${VERSION}`;
  return options.apiKey
    ? { 'x-api-key': options.apiKey, 'x-zeish-client': client }
    : { authorization: `Bearer ${options.bearerToken}`, 'x-zeish-client': client };
}

function envFileKey(): string | undefined {
  let text: string;
  try {
    text = readFileSync(join(homedir(), '.config', 'zeish.env'), 'utf8');
  } catch {
    return undefined;
  }
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    for (const prefix of ['ZEISH_API_KEY=', 'API_KEY=']) {
      if (line.startsWith(prefix)) {
        const value = line
          .slice(prefix.length)
          .trim()
          .replace(/^["']|["']$/g, '');
        if (value) return value;
      }
    }
  }
  return undefined;
}
