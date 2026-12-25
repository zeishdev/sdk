/**
 * Fails when a protobuf method has no SDK caller and no stated reason to be left out.
 * The reasons are in sdks/spec/spec.json, shared with the other clients.
 */
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { basename, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, test } from 'vitest';

const here = dirname(fileURLToPath(import.meta.url));
const PROTO = join(here, '../../../../packages/sandbox-sdk/proto');
const SRC = join(here, '../src');

interface Spec {
  not_called: Record<string, unknown>;
  not_yet_wrapped: Record<string, unknown>;
}
const SPEC: Spec = JSON.parse(readFileSync(join(here, '../../../spec/spec.json'), 'utf8'));
/** Generated lists of RPC names are not callers. */
const GENERATED = ['proto-ref.ts', 'spec.ts'];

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
    .filter(p => !GENERATED.includes(basename(p)))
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
    if (service in SPEC.not_called || id in SPEC.not_called) continue;
    const has = src.includes(`.${lower(method)}(`) || src.includes(`'${snake(method)}'`);
    if (id in SPEC.not_yet_wrapped) {
      if (has) stale.push(id);
    } else if (!has) {
      missing.push(id);
    }
  }
  expect(missing, 'no TypeScript SDK caller for').toEqual([]);
  expect(stale, 'now wrapped; remove from not_yet_wrapped in spec.json').toEqual([]);
});
