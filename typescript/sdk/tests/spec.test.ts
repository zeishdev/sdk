/** The SDK's public surface and retries match `sdks/spec/spec.json`, as every client's must. */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Code, ConnectError } from '@connectrpc/connect';
import ts from 'typescript';
import { expect, test } from 'vitest';
import { resolveOptions } from '../src/config.js';
import { codeName, translate } from '../src/errors.js';
import * as sdk from '../src/index.js';
import * as shared from '../src/spec.js';
import { call } from '../src/transport.js';
import { FakeBackend } from './fake-backend.js';

const here = dirname(fileURLToPath(import.meta.url));
interface Spec {
  errors: Record<string, string>;
  retry: { codes: string[] };
  operations: Record<string, string[] | 'property'>;
}
const SPEC: Spec = JSON.parse(readFileSync(join(here, '../../../spec/spec.json'), 'utf8'));

/** Classes that are not a property of the client. */
const HANDLES = {
  client: 'Zeish',
  sandbox: 'Sandbox',
  exec: 'Exec',
  exec_result: 'ExecResult',
  execution: 'Execution',
  terminal: 'Terminal',
  files: 'Files',
  artifacts: 'Artifacts',
  desktop: 'Desktop',
};
/** How this SDK spells arguments that the spec names. */
const RENAMED: Record<string, string> = {
  timeout_ms: 'timeout',
  start: 'from',
  end: 'to',
  viewport_width: 'viewport',
  viewport_height: 'viewport',
};
/** Parameters that group named arguments. */
const GROUPS = new Set(['options', '_options', 'target', 'fields', 'set']);
/** Python passes the owner token to each desktop call instead. */
const OWN_METHODS = new Set(['desktop.with_owner']);
/** `terminal` shares the options of the other commands. */
const OWN_ARGUMENTS: Record<string, string[]> = { 'exec.terminal': ['stdin', 'timeout'] };

const snake = (name: string) => name.replace(/[A-Z]/g, c => `_${c.toLowerCase()}`);
const named = (name: string) => RENAMED[snake(name)] ?? snake(name);

function surface(): { methods: Record<string, string[]>; properties: Set<string> } {
  const config = ts.readConfigFile(join(here, '../tsconfig.json'), ts.sys.readFile);
  const { options } = ts.parseJsonConfigFileContent(config.config, ts.sys, join(here, '..'));
  const entry = join(here, '../src/index.ts');
  const program = ts.createProgram([entry], options);
  const checker = program.getTypeChecker();
  const exported = new Map(
    checker
      .getExportsOfModule(checker.getSymbolAtLocation(program.getSourceFile(entry)!)!)
      .map(s => [s.name, s.flags & ts.SymbolFlags.Alias ? checker.getAliasedSymbol(s) : s])
  );
  const methods: Record<string, string[]> = {};
  const properties = new Set<string>();

  const flatten = (symbol: ts.Symbol): string[] => {
    if (!GROUPS.has(symbol.name)) return [named(symbol.name)];
    const type = checker.getNonNullableType(checker.getTypeOfSymbol(symbol));
    return (type.isUnion() ? type.types : [type]).flatMap(t => t.getProperties().flatMap(flatten));
  };
  const isPublic = (symbol: ts.Symbol) => {
    const node = symbol.valueDeclaration;
    if (!node || symbol.name.startsWith('__@')) return false;
    const hidden = ts.ModifierFlags.Private | ts.ModifierFlags.Protected;
    if (ts.getCombinedModifierFlags(node as ts.Declaration) & hidden) return false;
    return !ts.getJSDocTags(node).some(tag => tag.tagName.text === 'internal');
  };
  const add = (prefix: string, symbol: ts.Symbol) => {
    for (const member of checker.getDeclaredTypeOfSymbol(symbol).getProperties()) {
      const id = `${prefix}.${snake(member.name)}`;
      if (!isPublic(member) || OWN_METHODS.has(id)) continue;
      const [signature] = checker.getTypeOfSymbol(member).getCallSignatures();
      if (!signature) properties.add(id);
      else {
        const own = OWN_ARGUMENTS[id] ?? [];
        methods[id] = [...new Set(signature.parameters.flatMap(flatten))]
          .filter(name => !own.includes(name))
          .sort();
      }
    }
  };
  for (const [prefix, name] of Object.entries(HANDLES)) add(prefix, exported.get(name)!);
  for (const member of checker.getDeclaredTypeOfSymbol(exported.get('Zeish')!).getProperties()) {
    const symbol = checker.getTypeOfSymbol(member).symbol;
    if (symbol && symbol.flags & ts.SymbolFlags.Class && exported.get(symbol.name) === symbol) {
      add(snake(member.name), symbol);
    }
  }
  return { methods, properties };
}

test('public surface', { timeout: 60_000 }, () => {
  const { methods, properties } = surface();
  const operations = Object.entries(SPEC.operations);
  expect(methods).toEqual(Object.fromEntries(operations.filter(([, a]) => a !== 'property')));
  for (const [name, kind] of operations) {
    if (kind === 'property') expect(properties, name).toContain(name);
  }
});

const codes = Object.values(Code).filter((code): code is Code => typeof code === 'number');

test('every error kind has a class', () => {
  const classes: Record<string, unknown> = {
    auth: sdk.AuthError,
    invalid_request: sdk.InvalidRequestError,
    not_found: sdk.NotFoundError,
    not_supported: sdk.NotSupportedError,
    rate_limited: sdk.RateLimitedError,
    unavailable: sdk.UnavailableError,
  };
  for (const code of codes) {
    const error = translate(new ConnectError('x', code));
    const kind = SPEC.errors[codeName(code)];
    expect(error.constructor, codeName(code)).toBe(kind ? classes[kind] : sdk.ZeishError);
    expect(error.code).toBe(codeName(code));
  }
});

const noWait = { initialBackoffMs: 0, maxBackoffMs: 0 };

test('only listed calls and codes are retried', async () => {
  const options = resolveOptions({ apiKey: 'test-key', retry: noWait });
  for (const code of codes) {
    const tries = async (context: string, retry?: boolean) => {
      let count = 0;
      const fail = () => {
        count++;
        return Promise.reject(new ConnectError('x', code));
      };
      await expect(call(fail, options, { context, retry })).rejects.toBeInstanceOf(sdk.ZeishError);
      return count;
    };
    const listed = SPEC.retry.codes.includes(codeName(code)) ? shared.RETRY_ATTEMPTS : 1;
    expect(await tries('get_sandbox')).toBe(listed);
    expect(await tries('create_sandbox')).toBe(listed);
    expect(await tries('exec.start')).toBe(1);
    expect(await tries('get_sandbox', false)).toBe(1);
  }
});

test('a keyed call repeats its key', async () => {
  const keys: (string | undefined)[] = [];
  const fail = (_request: unknown, options?: { headers?: Record<string, string> }) => {
    keys.push(options?.headers?.['Idempotency-Key']);
    return Promise.reject(new ConnectError('x', Code.Unavailable));
  };
  const backend = new FakeBackend();
  Object.assign(backend, { resources: { createVolume: fail, deleteVolume: fail } });
  const client = new sdk.Zeish({ apiKey: 'test-key', backend, retry: noWait });

  await expect(client.volumes.create('data', 'eu', 10)).rejects.toThrow(sdk.UnavailableError);
  await expect(client.volumes.create('data', 'eu', 10)).rejects.toThrow(sdk.UnavailableError);
  const first = keys.slice(0, shared.RETRY_ATTEMPTS);
  const second = keys.slice(shared.RETRY_ATTEMPTS);
  expect(first).toEqual(Array(shared.RETRY_ATTEMPTS).fill(first[0]));
  expect(second).toEqual(Array(shared.RETRY_ATTEMPTS).fill(second[0]));
  expect(first[0]).toBeTruthy();
  expect(second[0]).not.toBe(first[0]);

  keys.length = 0;
  await expect(client.volumes.delete('v1')).rejects.toThrow(sdk.UnavailableError);
  expect(keys).toEqual([undefined]);
});
