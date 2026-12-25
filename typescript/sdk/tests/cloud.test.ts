/** Organization APIs (secrets, SSH keys, API keys, networks, volumes, regions) against the fake. */
import { create } from '@bufbuild/protobuf';
import { afterEach, beforeEach, expect, test } from 'vitest';
import {
  CreateNetworkResponseSchema,
  CreateVolumeResponseSchema,
  DeleteNetworkResponseSchema,
  DeleteVolumeResponseSchema,
  GetNetworkResponseSchema,
  GetVolumeResponseSchema,
  ListNetworksResponseSchema,
  ListRegionsResponseSchema,
  ListVolumesResponseSchema,
  NetworkSchema,
  RegionSchema,
  UpdateNetworkResponseSchema,
  UpdateVolumeResponseSchema,
  VolumeSchema,
} from '../src/gen/zeish/cloud/control/v1/resources_pb.js';
import {
  CreateTemplateResponseSchema,
  DeleteTemplateResponseSchema,
  ListTemplateVersionsResponseSchema,
  RevertTemplateResponseSchema,
  TemplateBuildSchema,
  TemplateBuildState,
  TemplateImageSchema,
  TemplateImageState,
  TemplateSchema,
  TemplateVersionSchema,
  UpdateTemplateResponseSchema,
} from '../src/gen/zeish/cloud/control/v1/templates_pb.js';
import {
  AddPortResponseSchema,
  CloseDesktopForkResponseSchema,
  CreateDesktopAccessResponseSchema,
  CreateTunnelAccessResponseSchema,
  GetMetricsResponseSchema,
  IngressAccessPolicy,
  IngressProtocol,
  LogFacetSchema,
  LogFacetValueSchema,
  LogHistogramBucketSchema,
  LogRecordSchema,
  LogSortDirection,
  OpenDesktopForkResponseSchema,
  QueryLogsResponseSchema,
  SandboxSchema,
  SyncSshKeysResponseSchema,
  UpdateSandboxResponseSchema,
} from '../src/gen/zeish/sandbox/control/v1/control_pb.js';
import {
  GetOrganizationLimitsResponseSchema,
  OrganizationLimitsSchema,
  UpdateOrganizationLimitsResponseSchema,
} from '../src/gen/zeish/cloud/control/v1/limits_pb.js';
import {
  ArtifactChangeKind,
  ArtifactChangeSchema,
  BatchGetDiffResponseSchema,
  FileMetadataSchema,
  GetDiffResponseSchema,
  GetWorkspaceChangesHashResponseSchema,
  ListArtifactsResponseSchema,
  ListStoredArtifactsResponseSchema,
  PersistArtifactsResponseSchema,
  RenamePathResponseSchema,
  RestoreArtifactsResponseSchema,
  StoredArtifactSchema,
} from '../src/gen/zeish/sandbox/data/v1/data_pb.js';
import { mkdtemp, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { SupportAttachmentContentSchema } from '../src/gen/zeish/cloud/control/v1/support_pb.js';
import {
  GetBrowserStatusResponseSchema,
  GetClipboardResponseSchema,
  GetCursorPositionResponseSchema,
  GetDesktopCapabilitiesResponseSchema,
  ListDesktopSessionsResponseSchema,
  MouseButton,
  NavigateUrlResponseSchema,
  OpenDesktopSessionResponseSchema,
  PerformActionsResponseSchema,
  ScreenshotResponseSchema,
  ScreenshotSchema,
  ScrollDirection,
} from '../src/gen/zeish/desktop/v1/desktop_pb.js';
import { EventKind, EventSchema } from '../src/gen/zeish/events/v1/events_pb.js';
import { InternetPolicy, Sandbox, Zeish } from '../src/index.js';
import { FakeBackend } from './fake-backend.js';

let fake: FakeBackend;
let client: Zeish;

beforeEach(() => {
  fake = new FakeBackend();
  client = new Zeish({ apiKey: 'test-key', backend: fake });
});
afterEach(() => client.close());

const last = (method: string) => fake.cloudCalls.filter(c => c.method === method).at(-1)!.request;

test('secrets send the json payload the API expects', async () => {
  fake.cloudReplies.set('create_secret', { id: 'sec_1', name: 'db' });
  const created = await client.secrets.create('db', 'hunter2', { providerKey: 'prod/db' });
  expect(created).toEqual({ id: 'sec_1', name: 'db' });
  expect(JSON.parse(last('create_secret').json)).toEqual({
    name: 'db',
    provider: 'vault',
    providerKey: 'prod/db',
    format: 'plaintext',
    value: 'hunter2',
  });

  await client.secrets.update('sec_1', { value: 'new', version: '2' });
  expect(last('update_secret').secretId).toBe('sec_1');
  expect(JSON.parse(last('update_secret').json)).toEqual({ value: 'new', version: '2' });
  await expect(client.secrets.update('sec_1', {})).rejects.toThrow('nothing to update');

  await client.secrets.get('sec_1');
  await client.secrets.delete('sec_1');
  expect(last('get_secret').secretId).toBe('sec_1');
  expect(last('delete_secret').secretId).toBe('sec_1');
});

test('secret listing returns decoded json', async () => {
  fake.cloudReplies.set('list_secrets', [{ id: 'a' }, { id: 'b' }]);
  expect((await client.secrets.list()).map(s => s.id)).toEqual(['a', 'b']);
});

test('secret grants and leases', async () => {
  await client.secrets.grant('sec_1', 'sbx_1', { env: 'DB_URL', mode: 'startup' });
  expect(last('grant_secret').secretId).toBe('sec_1');
  expect(JSON.parse(last('grant_secret').json)).toEqual({
    sandboxId: 'sbx_1',
    target: 'env',
    targetName: 'DB_URL',
    mode: 'startup',
  });
  await expect(client.secrets.grant('sec_1', 'sbx_1', {})).rejects.toThrow('exactly one');
  await expect(client.secrets.grant('sec_1', 'sbx_1', { env: 'A', file: '/b' })).rejects.toThrow(
    'exactly one'
  );

  await client.secrets.addGrant('sbx_1', 'sec_2', { file: '/run/key' });
  expect(last('grant_sandbox_secret').sandboxId).toBe('sbx_1');
  expect(JSON.parse(last('grant_sandbox_secret').json)).toEqual({
    secretId: 'sec_2',
    target: 'file',
    targetName: '/run/key',
  });

  await client.secrets.listGrants('sbx_1');
  await client.secrets.revokeGrant('sbx_1', 'grant_1');
  expect(last('list_sandbox_secret_grants').sandboxId).toBe('sbx_1');
  expect(last('revoke_sandbox_secret').grantId).toBe('grant_1');

  await client.secrets.lease('sbx_1');
  expect(last('mint_secret_lease').sandboxId).toBe('sbx_1');
  expect(JSON.parse(last('mint_secret_lease').json)).toEqual({ operation: 'command' });
});

test('ssh keys', async () => {
  fake.cloudReplies.set('list_ssh_keys', [{ id: 'k1' }]);
  expect(await client.sshKeys.list()).toEqual([{ id: 'k1' }]);
  await client.sshKeys.add('laptop', 'ssh-ed25519 AAAA');
  expect(last('create_ssh_key')).toMatchObject({
    name: 'laptop',
    publicKey: 'ssh-ed25519 AAAA',
    isManaged: false,
  });
  await client.sshKeys.createManaged('agent');
  expect(last('create_ssh_key')).toMatchObject({ name: 'agent', publicKey: '', isManaged: true });
  await client.sshKeys.delete('k1');
  expect(last('delete_ssh_key').id).toBe('k1');
});

test('api keys and identity mappings', async () => {
  await client.apiKeys.create('ci', ['MACHINE_READ'], { expiresAt: '2027-01-01T00:00:00Z' });
  expect(JSON.parse(last('create_api_key').json)).toEqual({
    name: 'ci',
    permissions: ['MACHINE_READ'],
    expiresAt: '2027-01-01T00:00:00Z',
  });
  await client.apiKeys.list();
  await client.apiKeys.revoke('key_1');
  expect(last('revoke_api_key').apiKeyId).toBe('key_1');

  await client.apiKeys.listIdentityMappings({ provider: 'arin' });
  expect(last('list_external_identity_mappings').provider).toBe('arin');
  await client.apiKeys.createIdentityMapping('org', 'ext', 'usr');
  expect(JSON.parse(last('create_external_identity_mapping').json)).toEqual({
    provider: 'arin',
    externalOrganizationId: 'org',
    externalUserId: 'ext',
    userId: 'usr',
  });
  await client.apiKeys.deleteIdentityMapping('map_1');
  expect(last('delete_external_identity_mapping').mappingId).toBe('map_1');
});

test('networks', async () => {
  const network = create(NetworkSchema, { id: 'net_1', name: 'n', slug: 'n', region: 'fra' });
  fake.cloudReplies.set(
    'list_networks',
    create(ListNetworksResponseSchema, { networks: [network] })
  );
  fake.cloudReplies.set('create_network', create(CreateNetworkResponseSchema, { network }));
  fake.cloudReplies.set('update_network', create(UpdateNetworkResponseSchema, { network }));
  fake.cloudReplies.set('get_network', create(GetNetworkResponseSchema, { network }));
  fake.cloudReplies.set('delete_network', create(DeleteNetworkResponseSchema, { network }));

  expect((await client.networks.list()).map(n => n.id)).toEqual(['net_1']);
  expect(await client.networks.create('n', 'fra', { slug: 'n' })).toEqual({
    id: 'net_1',
    name: 'n',
    slug: 'n',
    region: 'fra',
    createdAt: '',
  });
  expect(last('create_network').input).toMatchObject({ name: 'n', region: 'fra', slug: 'n' });

  await client.networks.update('net_1', { name: 'm' });
  expect(last('update_network').name).toBe('m');
  expect(last('update_network').slug).toBeUndefined();
  await expect(client.networks.update('net_1', {})).rejects.toThrow('nothing to update');
  await client.networks.get('net_1');
  await client.networks.delete('net_1');
  expect(last('get_network').id).toBe('net_1');
  expect(last('delete_network').id).toBe('net_1');
});

test('volumes and regions', async () => {
  const volume = create(VolumeSchema, {
    id: 'vol_1',
    name: 'v',
    slug: 'v',
    region: 'fra',
    sizeGb: 10,
  });
  fake.cloudReplies.set('create_volume', create(CreateVolumeResponseSchema, { volume }));
  fake.cloudReplies.set('list_volumes', create(ListVolumesResponseSchema, { volumes: [volume] }));
  fake.cloudReplies.set('update_volume', create(UpdateVolumeResponseSchema, { volume }));
  fake.cloudReplies.set('get_volume', create(GetVolumeResponseSchema, { volume }));
  fake.cloudReplies.set('delete_volume', create(DeleteVolumeResponseSchema, { volume }));
  fake.cloudReplies.set(
    'list_regions',
    create(ListRegionsResponseSchema, {
      regions: [create(RegionSchema, { id: 'fra', name: 'Frankfurt', location: 'DE' })],
    })
  );

  expect((await client.volumes.create('v', 'fra', 10)).sizeGb).toBe(10);
  expect(last('create_volume').input).toMatchObject({ name: 'v', region: 'fra', sizeGb: 10 });
  expect((await client.volumes.list()).map(v => v.id)).toEqual(['vol_1']);

  await client.volumes.update('vol_1', { sizeGb: 20 });
  expect(last('update_volume').sizeGb).toBe(20);
  expect(last('update_volume').name).toBeUndefined();
  await expect(client.volumes.update('vol_1', {})).rejects.toThrow('nothing to update');
  await client.volumes.get('vol_1');
  await client.volumes.delete('vol_1');
  expect(last('delete_volume').id).toBe('vol_1');

  expect(await client.regions.list()).toEqual([{ id: 'fra', name: 'Frankfurt', location: 'DE' }]);
});

test('template writes', async () => {
  const template = create(TemplateSchema, {
    id: 'tmpl_1',
    name: 'py',
    registryPath: 'r/py',
    image: create(TemplateImageSchema, {
      state: TemplateImageState.FAILED,
      failureReason: 'no layer',
    }),
    build: create(TemplateBuildSchema, { state: TemplateBuildState.BUILDING }),
  });
  fake.cloudReplies.set('create_template', create(CreateTemplateResponseSchema, { template }));
  fake.cloudReplies.set('update_template', create(UpdateTemplateResponseSchema, { template }));
  fake.cloudReplies.set('delete_template', create(DeleteTemplateResponseSchema, { template }));
  fake.cloudReplies.set('revert_template', create(RevertTemplateResponseSchema, { template }));
  fake.cloudReplies.set(
    'list_template_versions',
    create(ListTemplateVersionsResponseSchema, {
      versions: [
        create(TemplateVersionSchema, { id: 'v1', templateId: 'tmpl_1', versionNumber: 1 }),
      ],
    })
  );

  const made = await client.templates.create('py', { image: 'python:3.12' });
  expect(made.id).toBe('tmpl_1');
  expect([made.imageState, made.imageFailureReason]).toEqual(['failed', 'no layer']);
  expect([made.buildState, made.buildFailureReason]).toEqual(['building', '']);
  expect(last('create_template').source.source).toEqual({
    case: 'ociImageRef',
    value: 'python:3.12',
  });

  await client.templates.create('b', {
    buildContext: 'https://github.com/o/r.git#abc',
    dockerfile: 'Dockerfile.dev',
    buildArgs: { A: '1' },
    ingress: [{ internalPort: 8080, access: 'public' }],
  });
  const req = last('create_template');
  expect(req.source.source.case).toBe('buildContext');
  expect(req.source.source.value).toMatchObject({
    contextUrl: 'https://github.com/o/r.git#abc',
    dockerfile: 'Dockerfile.dev',
    buildArgs: { A: '1' },
  });
  expect(req.input.ingress[0]).toMatchObject({ internalPort: 8080, accessPolicy: 'public' });
  await expect(
    client.templates.create(undefined, { image: 'a', buildContext: 'b' })
  ).rejects.toThrow('not both');
  await expect(client.templates.create('x')).rejects.toThrow('registryPath');

  await client.templates.update('tmpl_1', { memoryMb: 1024 });
  expect(last('update_template')).toMatchObject({
    id: 'tmpl_1',
    memoryMb: 1024,
    setIngress: false,
  });
  await client.templates.update('tmpl_1', { ingress: [] });
  expect(last('update_template').setIngress).toBe(true);
  await expect(client.templates.update('tmpl_1', {})).rejects.toThrow('nothing to update');

  expect((await client.templates.versions('tmpl_1')).map(v => v.id)).toEqual(['v1']);
  await client.templates.revert('tmpl_1', 'v1');
  expect(last('revert_template').versionId).toBe('v1');
  await client.templates.delete('tmpl_1');
  expect(last('delete_template').id).toBe('tmpl_1');
});

test('sandbox control methods', async () => {
  const sandbox = create(SandboxSchema, { id: 'sbx-1', name: 'n' });
  fake.cloudReplies.set('update_sandbox', create(UpdateSandboxResponseSchema, { sandbox }));
  fake.cloudReplies.set('sync_ssh_keys', create(SyncSshKeysResponseSchema, { sandbox }));
  fake.cloudReplies.set('add_port', create(AddPortResponseSchema, { sandbox }));
  const sb = new Sandbox(client, sandbox);

  await sb.update({ name: 'm', cpu: 2, networkId: null, labels: { a: '1' }, volumeIds: [] });
  let req = last('update_sandbox');
  expect([req.id, req.name, req.cpu, req.memory]).toEqual(['sbx-1', 'm', 2, 0]);
  expect(req.clearNetworkId).toBe(true);
  expect(req.networkId).toBe('');
  expect(req.setLabels).toBe(true);
  expect(req.labels).toEqual({ a: '1' });
  expect(req.setVolumeIds).toBe(true);
  expect(req.volumeIds).toEqual([]);
  await sb.update({ networkId: 'net_1' });
  req = last('update_sandbox');
  expect([req.networkId, req.clearNetworkId, req.setLabels]).toEqual(['net_1', false, false]);
  expect(req.allowMachineReplacement).toBe(false);
  await sb.update({ cpu: 4, allowMachineReplacement: true });
  expect(last('update_sandbox').allowMachineReplacement).toBe(true);
  await expect(sb.update({})).rejects.toThrow('nothing to update');
  await expect(sb.update({ allowMachineReplacement: true })).rejects.toThrow('nothing to update');

  await sb.syncSshKeys();
  expect(last('sync_ssh_keys').id).toBe('sbx-1');

  await sb.addPort(8080, { protocol: 'udp', access: 'public' });
  req = last('add_port');
  expect([req.internalPort, req.externalPort]).toEqual([8080, 0]);
  expect(req.protocol).toBe(IngressProtocol.UDP);
  expect(req.accessPolicy).toBe(IngressAccessPolicy.PUBLIC);
  await expect(sb.addPort(1, { protocol: 'icmp' as 'tcp' })).rejects.toThrow('protocol');
});

test('sandbox observability and access', async () => {
  fake.cloudReplies.set(
    'query_logs',
    create(QueryLogsResponseSchema, {
      records: [
        create(LogRecordSchema, {
          id: 'l1',
          level: 'error',
          message: 'boom',
          attributes: { k: 'v' },
        }),
      ],
      nextCursor: 'c2',
      backend: 'store',
      histogram: [create(LogHistogramBucketSchema, { start: 't0', counts: { error: 1n } })],
      facets: [
        create(LogFacetSchema, {
          name: 'level',
          values: [create(LogFacetValueSchema, { value: 'error', count: 1n })],
        }),
      ],
    })
  );
  fake.cloudReplies.set(
    'get_metrics',
    create(GetMetricsResponseSchema, { metricsJson: '{"cpu":[1,2]}' })
  );
  fake.cloudReplies.set(
    'create_tunnel_access',
    create(CreateTunnelAccessResponseSchema, { wsUrl: 'wss://t', token: 'tok', expiresAt: 'soon' })
  );
  fake.cloudReplies.set(
    'create_desktop_access',
    create(CreateDesktopAccessResponseSchema, { token: 'd', vncUrl: 'vnc', display: 'd1' })
  );
  fake.cloudReplies.set(
    'open_desktop_fork',
    create(OpenDesktopForkResponseSchema, { token: 'f', ownerToken: 'own', scope: 'fork' })
  );
  fake.cloudReplies.set(
    'close_desktop_fork',
    create(CloseDesktopForkResponseSchema, { display: 'd2' })
  );
  const sb = new Sandbox(client, create(SandboxSchema, { id: 'sbx-1' }));

  const page = await sb.queryLogs('level:error', {
    limit: 50,
    ascending: true,
    histogramBuckets: 10,
  });
  let req = last('query_logs');
  expect([req.query, req.limit, req.histogramBuckets]).toEqual(['level:error', 50, 10]);
  expect(req.direction).toBe(LogSortDirection.ASCENDING);
  expect(page.nextCursor).toBe('c2');
  expect(page.records[0].attributes).toEqual({ k: 'v' });
  expect(page.histogram).toEqual([{ start: 't0', counts: { error: 1n } }]);
  expect(page.facets).toEqual({ level: { error: 1n } });
  await sb.queryLogs('', { cursor: 'c2' });
  expect(last('query_logs').direction).toBe(LogSortDirection.DESCENDING);

  expect(await sb.metrics({ from: 'a', to: 'b', step: '1m' })).toEqual({ cpu: [1, 2] });
  req = last('get_metrics');
  expect([req.from, req.to, req.step]).toEqual(['a', 'b', '1m']);

  const tunnel = await sb.tunnelAccess({ ttlSeconds: 60 });
  expect([tunnel.wsUrl, tunnel.token]).toEqual(['wss://t', 'tok']);
  expect(last('create_tunnel_access').ttlSeconds).toBe(60);

  const desktop = await sb.desktopAccess('d2');
  expect([desktop.vncUrl, last('create_desktop_access').display]).toEqual(['vnc', 'd2']);

  const fork = await sb.openDesktopFork({ viewportWidth: 800, viewportHeight: 600 });
  req = last('open_desktop_fork');
  expect([req.viewportWidth, req.viewportHeight, fork.ownerToken]).toEqual([800, 600, 'own']);
  const closed = await sb.closeDesktopFork('d2', 'own');
  req = last('close_desktop_fork');
  expect([req.display, req.ownerToken, closed.display]).toEqual(['d2', 'own', 'd2']);
});

test('organizations, usage and billing', async () => {
  fake.cloudReplies.set('list_members', [{ id: 'm1' }]);
  fake.cloudReplies.set('get_organization_usage', { sandboxes: 3 });
  expect(await client.organizations.members()).toEqual([{ id: 'm1' }]);
  await client.organizations.list();
  await client.organizations.roles();
  await client.organizations.invites();
  await client.organizations.invite('a@example.com', 'role_1');
  expect(JSON.parse(last('invite_member').json)).toEqual({
    email: 'a@example.com',
    roleId: 'role_1',
  });
  await client.organizations.cancelInvite('inv_1');
  expect(last('cancel_invite').resourceId).toBe('inv_1');
  await client.organizations.removeMember('m1');
  expect(last('remove_member').resourceId).toBe('m1');
  await client.organizations.acceptInvite('tok');
  expect(last('accept_invite').token).toBe('tok');

  expect(await client.usage.organization()).toEqual({ sandboxes: 3 });
  await client.usage.sandboxes({ page: 2, pageSize: 10, state: 'running' });
  expect(last('get_organization_sandbox_usage')).toMatchObject({
    page: 2,
    pageSize: 10,
    state: 'running',
  });
  await client.usage.sandbox('sbx-1', { from: 'a', to: 'b' });
  expect(last('get_sandbox_usage')).toMatchObject({ sandboxId: 'sbx-1', from: 'a', to: 'b' });
  const history = { spans: [{ state: 'running' }] };
  fake.cloudReplies.set('get_sandbox_state_history', history);
  expect(await client.usage.stateHistory('sbx-1', { from: 'a', to: 'b' })).toEqual(history);
  expect(last('get_sandbox_state_history')).toMatchObject({
    sandboxId: 'sbx-1',
    from: 'a',
    to: 'b',
  });

  fake.cloudReplies.set('list_invoices', { organizationId: 'o', invoices: [{ id: 'i1' }] });
  expect((await client.billing.invoices()).invoices).toEqual([{ id: 'i1' }]);
  await client.billing.usage({ from: 'a', to: 'b' });
  expect(last('get_usage')).toMatchObject({ from: 'a', to: 'b' });
  await client.billing.estimate();
  await client.billing.pricing();
  await client.billing.status();
  await client.billing.credits();
  await client.billing.health();
  for (const m of [
    'get_estimate',
    'list_invoices',
    'get_pricing',
    'get_status',
    'get_credits',
    'get_health',
  ]) {
    expect(last(m)).toBeDefined();
  }
  await client.billing.invoice('inv_1');
  expect(last('get_invoice').invoiceId).toBe('inv_1');
  await client.billing.portalSession({ returnUrl: 'https://x' });
  expect(last('create_portal_session').returnUrl).toBe('https://x');
  await client.billing.checkoutSession('pro', { successUrl: 's', cancelUrl: 'c' });
  expect(last('create_checkout_session')).toMatchObject({
    planId: 'pro',
    successUrl: 's',
    cancelUrl: 'c',
  });
  await client.billing.redeemCoupon('FREE');
  expect(last('redeem_coupon').code).toBe('FREE');
});

test('limits, audit, users and auth', async () => {
  fake.cloudReplies.set(
    'get_organization_limits',
    create(GetOrganizationLimitsResponseSchema, {
      limits: create(OrganizationLimitsSchema, { maxSandboxes: 5 }),
    })
  );
  fake.cloudReplies.set(
    'update_organization_limits',
    create(UpdateOrganizationLimitsResponseSchema, {
      limits: create(OrganizationLimitsSchema, { maxSandboxes: 10 }),
    })
  );
  fake.cloudReplies.set('get_current_user', { id: 'usr_1' });

  expect(await client.limits.get()).toMatchObject({ maxSandboxes: 5 });
  expect(
    await client.limits.update({ set: { maxSandboxes: 10 }, clear: ['maxCpuCores'] })
  ).toMatchObject({ maxSandboxes: 10 });
  const req = last('update_organization_limits');
  expect(req.maxSandboxes).toBe(10);
  expect(req.clearMaxCpuCores).toBe(true);
  expect(req.maxMemoryMb).toBeUndefined();
  await expect(client.limits.update({ set: { maxNope: 1 } as never })).rejects.toThrow(
    'unknown limit'
  );
  await expect(client.limits.update({ clear: ['maxNope' as never] })).rejects.toThrow(
    'unknown limit'
  );
  await expect(
    client.limits.update({ set: { maxSandboxes: 1 }, clear: ['maxSandboxes'] })
  ).rejects.toThrow('both set and cleared');
  await expect(client.limits.update({})).rejects.toThrow('nothing to update');

  fake.cloudReplies.set('get_logs', [{ id: 'a1' }]);
  expect(await client.audit.logs({ limit: 20, offset: 40 })).toEqual([{ id: 'a1' }]);
  expect(last('get_logs')).toMatchObject({ limit: 20, offset: 40 });
  expect(await client.users.current()).toEqual({ id: 'usr_1' });
  await client.auth.checkPermissions();
  expect(last('check_permissions')).toBeDefined();
});

test('internet policies', async () => {
  fake.cloudReplies.set('get_organization_policy', { mode: 'allow_all' });
  expect(await client.internetPolicies.get()).toEqual({ mode: 'allow_all' });
  await client.internetPolicies.list();
  await client.internetPolicies.get({ templateId: 'tmpl_1' });
  expect(last('get_template_policy').templateId).toBe('tmpl_1');
  await client.internetPolicies.get({ sandboxId: 'sbx_1' });
  expect(last('get_sandbox_policy').sandboxId).toBe('sbx_1');

  await client.internetPolicies.set(InternetPolicy.denyAll());
  expect(JSON.parse(last('update_organization_policy').json)).toBeTruthy();
  await client.internetPolicies.set({ mode: 'allow_all' }, { templateId: 'tmpl_1' });
  expect(last('update_template_policy')).toMatchObject({ templateId: 'tmpl_1' });
  expect(JSON.parse(last('update_template_policy').json)).toEqual({ mode: 'allow_all' });
  await client.internetPolicies.set(null, { sandboxId: 'sbx_1' });
  expect(fake.policyRules.get('sbx_1')).toBe('null');
  await client.internetPolicies.set(null, { templateId: 'tmpl_1' });
  expect(last('update_template_policy').json).toBe('null');
  await expect(client.internetPolicies.set(null)).rejects.toThrow('organization rule');
  await expect(client.internetPolicies.get({ sandboxId: 'a', templateId: 'b' })).rejects.toThrow(
    'not both'
  );
});

test('volume files', async () => {
  fake.cloudReplies.set('list_volume_directory', [{ name: 'a.txt' }]);
  fake.cloudReplies.set('read_volume_file', { content: 'hello' });
  expect(await client.volumes.listFiles('vol_1')).toEqual([{ name: 'a.txt' }]);
  expect(last('list_volume_directory')).toMatchObject({ volumeId: 'vol_1', path: '/' });
  expect(await client.volumes.readFile('vol_1', '/a.txt')).toBe('hello');
  expect(last('read_volume_file').path).toBe('/a.txt');
});

test('workspace diff, rename and artifacts', async () => {
  const diff = create(GetDiffResponseSchema, {
    changes: [
      create(ArtifactChangeSchema, {
        path: 'a.txt',
        kind: ArtifactChangeKind.MODIFIED,
        sizeBytes: 3n,
        modifiedAtUnixMs: 7n,
      }),
    ],
    baselineCreated: true,
  });
  const replies: Record<string, unknown> = {
    rename_path: create(RenamePathResponseSchema, {
      metadata: create(FileMetadataSchema, { path: 'b', name: 'b' }),
    }),
    get_workspace_changes_hash: create(GetWorkspaceChangesHashResponseSchema, {
      hash: 'abc',
      fileCount: 2n,
    }),
    get_diff: diff,
    batch_get_diff: create(BatchGetDiffResponseSchema, { results: { src: diff } }),
    list_artifacts: create(ListArtifactsResponseSchema, {
      entries: [create(FileMetadataSchema, { path: 'out/x', name: 'x' })],
    }),
    persist_artifacts: create(PersistArtifactsResponseSchema, {
      archivePath: '/a.tgz',
      sizeBytes: 9n,
      sha256: 'h',
    }),
    restore_artifacts: create(RestoreArtifactsResponseSchema, { fileCount: 4n }),
    list_stored_artifacts: create(ListStoredArtifactsResponseSchema, {
      artifacts: [
        create(StoredArtifactSchema, {
          name: 'n',
          sizeBytes: 1n,
          createdAtUnixMs: 2n,
          sha256: 's',
        }),
      ],
    }),
  };
  for (const [method, reply] of Object.entries(replies)) fake.cloudReplies.set(method, reply);
  const sb = await client.sandboxes.create({ template: 't' });

  expect((await sb.files.rename('a', 'b', { overwrite: true })).path).toBe('b');
  expect(last('rename_path')).toMatchObject({
    sourcePath: 'a',
    destinationPath: 'b',
    overwrite: true,
  });
  expect(await sb.files.changesHash('src')).toEqual({ hash: 'abc', fileCount: 2 });
  expect(last('get_workspace_changes_hash').path).toBe('src');

  const result = await sb.files.diff('src', { refreshBaseline: true });
  expect(result.baselineCreated).toBe(true);
  expect(result.changes).toEqual([{ path: 'a.txt', kind: 'modified', size: 3, modifiedAtMs: 7 }]);
  expect(last('get_diff').refreshBaseline).toBe(true);
  expect((await sb.files.batchDiff(['src'])).src.changes[0].path).toBe('a.txt');
  expect(last('batch_get_diff').paths).toEqual(['src']);

  expect((await sb.artifacts.list('out')).map(f => f.path)).toEqual(['out/x']);
  expect(await sb.artifacts.persist('run1', ['out'])).toEqual({
    archivePath: '/a.tgz',
    size: 9,
    sha256: 'h',
  });
  expect(last('persist_artifacts')).toMatchObject({ name: 'run1', paths: ['out'] });
  expect(await sb.artifacts.restore('run1', 'dest')).toBe(4);
  expect(last('restore_artifacts').destination).toBe('dest');
  expect(await sb.artifacts.stored()).toEqual([
    { name: 'n', size: 1, createdAtMs: 2, sha256: 's' },
  ]);
});

test('terminal streams both ways', async () => {
  const sb = await client.sandboxes.create({ template: 't' });
  const term = sb.exec.terminal('bash', { cols: 100, rows: 30, cwd: '/tmp' });
  await term.write('hello\n');
  await term.resize(120, 40);
  await term.write(new TextEncoder().encode('exit\n'));
  const chunks: Uint8Array[] = [];
  for await (const chunk of term) chunks.push(chunk);
  expect(Buffer.concat(chunks).toString()).toBe('HELLO\n');
  expect(term.exitCode).toBe(7);
  const sent = fake.cloudCalls.filter(c => c.method === 'open_terminal').map(c => c.request);
  expect(sent[0].payload.case).toBe('open');
  expect(sent[0].payload.value).toMatchObject({ workingDir: '/tmp' });
  expect(sent[0].payload.value.shell).toBe('bash');
  expect(sent[1].payload.value).toMatchObject({ cols: 100, rows: 30 });
  expect(sent[3].payload.value).toMatchObject({ cols: 120, rows: 40 });
});

test('watchEvents streams runtime events', async () => {
  fake.cloudReplies.set('watch_events', [
    create(EventSchema, {
      kind: EventKind.EXECUTION_STARTED,
      sandboxId: 'sbx',
      timestampUnixMs: 5n,
      attributes: { k: 'v' },
    }),
    create(EventSchema, { kind: EventKind.SANDBOX_STOPPED, message: 'bye' }),
  ]);
  const sb = await client.sandboxes.create({ template: 't' });
  const events = [];
  for await (const e of sb.watchEvents({ afterCursor: 'c1' })) events.push(e);
  expect(events.map(e => e.kind)).toEqual(['execution_started', 'sandbox_stopped']);
  expect([events[0].timestampMs, events[0].attributes]).toEqual([5, { k: 'v' }]);
  expect(events[1].message).toBe('bye');
  expect(last('watch_events')).toMatchObject({ sandboxId: sb.id, afterCursor: 'c1' });
});

test('support tickets', async () => {
  fake.cloudReplies.set('list_tickets', { tickets: [{ id: 't1' }], attachmentsEnabled: true });
  fake.cloudReplies.set('get_ticket', { id: 't1', messages: [] });
  fake.cloudReplies.set('create_ticket', { id: 't2' });
  expect(await client.support.list()).toEqual([{ id: 't1' }]);
  expect((await client.support.get('t1')).id).toBe('t1');
  expect(last('get_ticket').ticketId).toBe('t1');
  expect(await client.support.create('broken', 'details', { sandboxId: 'sbx' })).toEqual({
    id: 't2',
  });
  expect(last('create_ticket')).toMatchObject({
    subject: 'broken',
    body: 'details',
    sandboxId: 'sbx',
  });
  await client.support.reply('t1', 'more');
  expect(last('reply_ticket')).toMatchObject({ ticketId: 't1', body: 'more' });
  await client.support.resolve('t1');
  expect(last('resolve_ticket').ticketId).toBe('t1');
});

test('support attachments', async () => {
  fake.cloudReplies.set('upload_attachment', { id: 'a1', fileName: 'log.txt', size: 5 });
  fake.cloudReplies.set(
    'download_attachment',
    create(SupportAttachmentContentSchema, {
      fileName: 'log.txt',
      contentType: 'text/plain',
      content: new TextEncoder().encode('hello'),
    })
  );
  const dir = await mkdtemp(join(tmpdir(), 'zeish-support-'));
  const path = join(dir, 'log.txt');
  await writeFile(path, 'hello');
  expect((await client.support.attach('t1', 'm1', path)).id).toBe('a1');
  expect(last('upload_attachment')).toMatchObject({
    ticketId: 't1',
    messageId: 'm1',
    fileName: 'log.txt',
  });
  expect(Buffer.from(last('upload_attachment').content).toString()).toBe('hello');
  await client.support.attach('t1', 'm1', new Uint8Array([1]), { fileName: 'raw.bin' });
  expect(last('upload_attachment').fileName).toBe('raw.bin');
  await expect(client.support.attach('t1', 'm1', new Uint8Array([1]))).rejects.toThrow(TypeError);
  const file = await client.support.download('a1');
  expect([file.fileName, file.contentType, Buffer.from(file.content).toString()]).toEqual([
    'log.txt',
    'text/plain',
    'hello',
  ]);
  expect(last('download_attachment').attachmentId).toBe('a1');
});

test('volume download link', async () => {
  fake.cloudReplies.set('create_volume_download_link', {
    path: '/api/v1/volume-downloads/tok',
    expiresInSeconds: 60,
  });
  const link = await client.volumes.downloadLink('vol1');
  expect(link).toEqual({
    url: `${client.options.apiUrl}/api/v1/volume-downloads/tok`,
    expiresInSeconds: 60,
  });
  expect(last('create_volume_download_link').volumeId).toBe('vol1');
});

test('desktop', async () => {
  const shot = create(ScreenshotSchema, {
    data: new Uint8Array([1]),
    width: 10,
    height: 20,
    display: 'd1',
    capturedAtUnixMs: 9n,
  });
  const set = (method: string, reply: unknown) => fake.cloudReplies.set(method, reply);
  set(
    'get_desktop_capabilities',
    create(GetDesktopCapabilitiesResponseSchema, {
      displayAvailable: true,
      clipboard: true,
      missing: ['vnc'],
    })
  );
  set(
    'perform_actions',
    create(PerformActionsResponseSchema, {
      actionCount: 3,
      durationMs: 12n,
      screenshot: shot,
      cursorPosition: { x: 4, y: 5 },
      error: 'boom',
      failedActionIndex: 1,
    })
  );
  set('screenshot', create(ScreenshotResponseSchema, { screenshot: shot }));
  set(
    'get_cursor_position',
    create(GetCursorPositionResponseSchema, { cursorPosition: { x: 1, y: 2 } })
  );
  set('get_clipboard', create(GetClipboardResponseSchema, { text: 'clip' }));
  set(
    'open_desktop_session',
    create(OpenDesktopSessionResponseSchema, { session: { display: 'd2', cdpPort: 9224 } })
  );
  set(
    'list_desktop_sessions',
    create(ListDesktopSessionsResponseSchema, {
      sessions: [{ display: 'd1' }, { display: 'd2' }],
    })
  );
  set('navigate_url', create(NavigateUrlResponseSchema, { targetId: 'tgt' }));
  set(
    'get_browser_status',
    create(GetBrowserStatusResponseSchema, { running: true, cdpReady: true, restartCount: 2 })
  );
  const d = (await client.sandboxes.create({ template: 't' })).desktop;
  fake.displayOwners.set('d3', 'own-1');

  const caps = await d.capabilities();
  expect([caps.displayAvailable, caps.clipboard, caps.missing]).toEqual([true, true, ['vnc']]);

  const result = await d.act(
    [
      { type: 'click', x: 10, y: 20, button: 'right', count: 2, modifiers: 'ctrl' },
      { type: 'text', text: 'hi' },
      { type: 'key', key: 'Return', holdMs: 5 },
      { type: 'scroll', x: 1, y: 2, direction: 'up', amount: 4 },
      {
        type: 'drag',
        path: [
          [0, 0],
          [5, 5],
        ],
      },
      { type: 'move', x: 3, y: 3 },
      { type: 'mouseDown' },
      { type: 'mouseUp', button: 'middle' },
      { type: 'wait', ms: 50 },
      { type: 'screenshot' },
      { type: 'cursorPosition' },
    ],
    { display: 'd2', description: 'demo' }
  );
  expect(result.ok).toBe(false);
  expect([result.failedIndex, result.cursor, result.durationMs]).toEqual([1, [4, 5], 12]);
  expect(result.screenshot).toMatchObject({ width: 10, height: 20, capturedAtMs: 9 });
  const req = last('perform_actions');
  expect([req.display, req.description]).toEqual(['d2', 'demo']);
  expect(req.actions.map((a: { action: { case: string } }) => a.action.case)).toEqual([
    'click', 'type', 'key', 'scroll', 'drag', 'mouseMove', 'mouseDown', 'mouseUp', 'wait',
    'screenshot', 'cursorPosition',
  ]); // prettier-ignore
  expect(req.actions[0].action.value).toMatchObject({
    button: MouseButton.RIGHT,
    count: 2,
    modifierKeys: 'ctrl',
  });
  expect(req.actions[3].action.value.direction).toBe(ScrollDirection.UP);
  await expect(d.act([{ type: 'click', x: 0, y: 0, button: 'nope' as never }])).rejects.toThrow(
    TypeError
  );

  // the desktop got its own credential, and a fork display needs its owner token
  expect(last('create_desktop_access').id).toBeTruthy();
  await expect(d.screenshot('d3')).rejects.toThrow();
  expect((await d.withOwner('own-1').screenshot('d3')).width).toBe(10);
  expect((await d.screenshot()).width).toBe(10);
  expect(await d.cursorPosition()).toEqual([1, 2]);
  expect(await d.getClipboard()).toBe('clip');
  await d.setClipboard('new', 'd2');
  expect(last('set_clipboard')).toMatchObject({ display: 'd2', text: 'new' });

  const s = await d.openSession({ scope: 's', ownerToken: 'o', viewport: [800, 600] });
  expect([s.display, s.cdpPort]).toEqual(['d2', 9224]);
  expect(last('open_desktop_session')).toMatchObject({
    scope: 's',
    ownerToken: 'o',
    viewportWidth: 800,
  });
  expect((await d.getSession('d2')).display).toBe('');
  expect((await d.sessions()).map(x => x.display)).toEqual(['d1', 'd2']);
  await d.closeSession('d2', { ownerToken: 'o' });
  expect(last('close_desktop_session').ownerToken).toBe('o');

  await d.prepareBrowser();
  expect(last('prepare_browser').display).toBe('d1');
  await d.newWindow('https://a');
  expect(last('new_window').url).toBe('https://a');
  expect(await d.navigate('https://b', 'd2')).toBe('tgt');
  expect((await d.browserStatus()).restartCount).toBe(2);
  await d.closeBrowser('d2');
  expect(last('close_browser').display).toBe('d2');
});
