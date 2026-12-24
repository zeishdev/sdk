/**
 * Fails when a protobuf method has no SDK caller and no stated reason to be left out.
 * Modelled on cmd/zeishctl/src/coverage.rs; the Python SDK has the same test and lists.
 */
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, test } from 'vitest';

const here = dirname(fileURLToPath(import.meta.url));
const PROTO = join(here, '../../../../packages/sandbox-sdk/proto');
const SRC = join(here, '../src');

/** Whole services the SDK deliberately does not call. */
const SKIPPED_SERVICES: Record<string, string> = {
  AdminService: 'Superadmin only.',
  McpGuestControlService: "Served by the guest for the platform's own MCP supervisor.",
  McpControlService: 'Declared in the schema, but neither apps/api nor sandboxd serves it.',
  AppService: 'Serves the zeishctl installer and the dashboard banner; not an agent workflow.',
  SandboxSessionService: 'Hand fencing for external harnesses; apps/api does not serve it.',
};

/** Single methods the SDK deliberately does not call. */
const SKIPPED_METHODS: Record<string, string> = {
  'TemplateService.AdminUpdateTemplate': 'Platform operator action.',
  'BillingService.ClosePeriod': 'Platform operator action.',
  'AuthService.Logout': 'Ends a dashboard cookie session; the SDK authenticates with API keys.',
  'FilesService.ListDirectory': 'Duplicate of the sandbox data plane behind `sandbox.files`.',
  'FilesService.ReadFile': 'Duplicate of the sandbox data plane behind `sandbox.files`.',
  'FilesService.WriteFile': 'Duplicate of the sandbox data plane behind `sandbox.files`.',
  'SandboxDataService.ReadFile': 'Unary form; `sandbox.files.read` uses ReadFileStream.',
  'SandboxDataService.WriteFile': 'Unary form; `sandbox.files.write` uses WriteFileStream.',
  'SupportService.AdminListTickets': 'Superadmin only.',
  'SupportService.AdminGetTicket': 'Superadmin only.',
  'SupportService.AdminReplyTicket': 'Superadmin only.',
  'SupportService.AdminSetTicketStatus': 'Superadmin only.',
  'SupportService.AdminGetOperations': 'Superadmin only.',
  'SupportService.AdminQueryLogs': 'Superadmin only.',
};

/**
 * Methods the SDK does not wrap yet ('*' = the whole service). Shrink-only: wrapping
 * one fails the test until it is deleted from here, so the list cannot go stale.
 */
const NOT_YET_WRAPPED: Record<string, string[]> = {
  SandboxControlService: ['GetLiveMetrics', 'ListLiveMetrics'],
};

function walk(dir: string, ext: string, skip: (p: string) => boolean = () => false): string[] {
  return readdirSync(dir).flatMap(name => {
    const path = join(dir, name);
    if (skip(path)) return [];
    return statSync(path).isDirectory() ? walk(path, ext, skip) : path.endsWith(ext) ? [path] : [];
  });
}

const snake = (m: string) => m.replace(/(?!^)([A-Z])/g, '_$1').toLowerCase();
const lower = (m: string) => m[0].toLowerCase() + m.slice(1);

test.skipIf(!existsSync(PROTO))('every user-facing RPC has a caller', () => {
  const src = walk(SRC, '.ts', p => p.endsWith('/gen'))
    .filter(p => !p.endsWith('proto-ref.ts'))
    .map(p => readFileSync(p, 'utf8'))
    .join('\n');
  const rpcs: [string, string][] = [];
  for (const file of walk(PROTO, '.proto').sort()) {
    let service = '';
    for (const raw of readFileSync(file, 'utf8').split('\n')) {
      const line = raw.trim();
      service = /^service (\w+)/.exec(line)?.[1] ?? service;
      const m = /^rpc (\w+)/.exec(line);
      if (m) rpcs.push([service, m[1]]);
    }
  }
  expect(rpcs.length).toBeGreaterThan(100);
  const missing: string[] = [];
  const stale: string[] = [];
  for (const [service, method] of rpcs) {
    const id = `${service}.${method}`;
    if (service in SKIPPED_SERVICES || id in SKIPPED_METHODS) continue;
    const has = src.includes(`.${lower(method)}(`) || src.includes(`'${snake(method)}'`);
    const listed = NOT_YET_WRAPPED[service] ?? [];
    if (listed.includes('*') || listed.includes(method)) {
      if (has) stale.push(id);
    } else if (!has) {
      missing.push(id);
    }
  }
  expect(missing, 'no TypeScript SDK caller for').toEqual([]);
  expect(stale, 'now wrapped; remove from NOT_YET_WRAPPED').toEqual([]);
});
