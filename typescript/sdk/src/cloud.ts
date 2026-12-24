/**
 * Organization APIs: secrets, SSH keys, API keys and identity mappings, networks,
 * volumes and regions.
 *
 * The secrets, SSH key and API key services answer with free-form JSON, returned here as
 * plain values. Resource (networks, volumes, regions) returns typed objects. The
 * organization is taken from the credential, so no method asks for one.
 */
import { create, toJson } from '@bufbuild/protobuf';
import { ValueSchema } from '@bufbuild/protobuf/wkt';
import type { JsonObject, JsonValue } from '@bufbuild/protobuf';
import { VolumeFilesRequestSchema } from './gen/zeish/cloud/control/v1/files_pb.js';
import {
  InternetPolicyRequestSchema,
  type InternetPolicyRequest,
} from './gen/zeish/cloud/control/v1/internet_policy_pb.js';
import {
  ProgrammaticAccessRequestSchema,
  type ProgrammaticAccessRequest,
  type ProgrammaticAccessResponse,
} from './gen/zeish/cloud/control/v1/programmatic_access_pb.js';
import {
  CreateNetworkRequestSchema,
  CreateVolumeRequestSchema,
  DeleteNetworkRequestSchema,
  DeleteVolumeRequestSchema,
  GetNetworkRequestSchema,
  GetVolumeRequestSchema,
  ListNetworksRequestSchema,
  ListRegionsRequestSchema,
  ListVolumesRequestSchema,
  NetworkInputSchema,
  UpdateNetworkRequestSchema,
  UpdateVolumeRequestSchema,
  VolumeInputSchema,
  type Network as NetworkMessage,
  type Volume as VolumeMessage,
} from './gen/zeish/cloud/control/v1/resources_pb.js';
import {
  SecretsRequestSchema,
  type SecretsRequest,
} from './gen/zeish/cloud/control/v1/secrets_pb.js';
import {
  CreateSshKeyRequestSchema,
  DeleteSshKeyRequestSchema,
  ListSshKeysRequestSchema,
} from './gen/zeish/cloud/control/v1/ssh_keys_pb.js';
import type { Value } from '@bufbuild/protobuf/wkt';
import type { Zeish } from './client.js';

/** @internal A response whose payload is one `json` Value. */
interface JsonResponse {
  json?: Value;
}

/** @internal The serialized `json` string field the JSON services carry; undefined values are dropped. */
export function payload(fields: Record<string, unknown>): string {
  return JSON.stringify(
    Object.fromEntries(Object.entries(fields).filter(([, v]) => v !== undefined))
  );
}

export function decode<T = JsonValue>(resp: JsonResponse): T {
  return (resp.json ? toJson(ValueSchema, resp.json) : null) as T;
}

/** A grant target: exactly one of an environment variable or a file path. */
export interface GrantTarget {
  /** Expose the secret as this environment variable. */
  env?: string;
  /** Write the secret to this path in the sandbox. */
  file?: string;
  mode?: 'startup' | 'command';
}

function grantTarget(t: GrantTarget): Record<string, unknown> {
  if ((t.env === undefined) === (t.file === undefined)) {
    throw new TypeError('pass exactly one of env or file');
  }
  return {
    target: t.env !== undefined ? 'env' : 'file',
    targetName: t.env ?? t.file,
    mode: t.mode,
  };
}

/** `zeish.secrets`. Secret values are write-only: reads never return them. */
export class Secrets {
  constructor(private readonly client: Zeish) {}

  private async send(
    method: string,
    fn: (
      o: Parameters<Parameters<Zeish['control']>[1]>[0],
      req: SecretsRequest
    ) => Promise<JsonResponse>,
    fields: Partial<Omit<SecretsRequest, '$typeName' | '$unknown'>>,
    idempotent = false
  ): Promise<JsonValue> {
    const req = create(SecretsRequestSchema, fields);
    return decode(await this.client.control(method, o => fn(o, req), { idempotent }));
  }

  async list(): Promise<JsonObject[]> {
    return (await this.send(
      'list_secrets',
      (o, r) => this.client.backend.secrets.listSecrets(r, o),
      {},
      true
    )) as JsonObject[];
  }

  async get(secretId: string): Promise<JsonObject> {
    return (await this.send(
      'get_secret',
      (o, r) => this.client.backend.secrets.getSecret(r, o),
      { secretId },
      true
    )) as JsonObject;
  }

  /** `provider` is `vault`, `aws_secrets_manager` or `gcp_secret_manager`; `format` is `plaintext` or `json`. */
  async create(
    name: string,
    value: string,
    options: { provider?: string; providerKey?: string; format?: string } = {}
  ): Promise<JsonObject> {
    const json = payload({
      name,
      provider: options.provider ?? 'vault',
      providerKey: options.providerKey,
      format: options.format ?? 'plaintext',
      value,
    });
    return (await this.send(
      'create_secret',
      (o, r) => this.client.backend.secrets.createSecret(r, o),
      { json }
    )) as JsonObject;
  }

  async update(
    secretId: string,
    fields: { name?: string; value?: string; format?: string; version?: string }
  ): Promise<JsonObject> {
    const json = payload(fields);
    if (json === '{}') throw new TypeError('nothing to update; pass at least one field');
    return (await this.send(
      'update_secret',
      (o, r) => this.client.backend.secrets.updateSecret(r, o),
      { secretId, json }
    )) as JsonObject;
  }

  async delete(secretId: string): Promise<void> {
    await this.send('delete_secret', (o, r) => this.client.backend.secrets.deleteSecret(r, o), {
      secretId,
    });
  }

  /** Expose a secret to a sandbox as an environment variable or a file. */
  async grant(secretId: string, sandboxId: string, target: GrantTarget): Promise<JsonObject> {
    const json = payload({ sandboxId, ...grantTarget(target) });
    return (await this.send(
      'grant_secret',
      (o, r) => this.client.backend.secrets.grantSecret(r, o),
      { secretId, json }
    )) as JsonObject;
  }

  /** Mint a short-lived lease for a sandbox's granted secrets. */
  async lease(
    sandboxId: string,
    operation: 'startup' | 'command' | 'file' = 'command'
  ): Promise<JsonObject> {
    const json = payload({ operation });
    return (await this.send(
      'mint_secret_lease',
      (o, r) => this.client.backend.secrets.mintSecretLease(r, o),
      { sandboxId, json }
    )) as JsonObject;
  }

  async listGrants(sandboxId: string): Promise<JsonObject[]> {
    return (await this.send(
      'list_sandbox_secret_grants',
      (o, r) => this.client.backend.secrets.listSandboxSecretGrants(r, o),
      { sandboxId },
      true
    )) as JsonObject[];
  }

  async addGrant(sandboxId: string, secretId: string, target: GrantTarget): Promise<JsonObject> {
    const json = payload({ secretId, ...grantTarget(target) });
    return (await this.send(
      'grant_sandbox_secret',
      (o, r) => this.client.backend.secrets.grantSandboxSecret(r, o),
      { sandboxId, json }
    )) as JsonObject;
  }

  async revokeGrant(sandboxId: string, grantId: string): Promise<void> {
    await this.send(
      'revoke_sandbox_secret',
      (o, r) => this.client.backend.secrets.revokeSandboxSecret(r, o),
      { sandboxId, grantId }
    );
  }
}

/** `zeish.sshKeys`. */
export class SshKeys {
  constructor(private readonly client: Zeish) {}

  async list(): Promise<JsonObject[]> {
    const resp = await this.client.control(
      'list_ssh_keys',
      o => this.client.backend.sshKeys.listSshKeys(create(ListSshKeysRequestSchema), o),
      { idempotent: true }
    );
    return decode<JsonObject[]>(resp);
  }

  async add(name: string, publicKey: string): Promise<JsonObject> {
    const req = create(CreateSshKeyRequestSchema, { name, publicKey });
    return decode(
      await this.client.control(
        'create_ssh_key',
        o => this.client.backend.sshKeys.createSshKey(req, o),
        { idempotent: false }
      )
    );
  }

  /**
   * Have the server generate the key pair. The response carries the private key, which is
   * shown only once. User sessions only; API keys cannot do this.
   */
  async createManaged(name: string): Promise<JsonObject> {
    const req = create(CreateSshKeyRequestSchema, { name, isManaged: true });
    return decode(
      await this.client.control(
        'create_ssh_key',
        o => this.client.backend.sshKeys.createSshKey(req, o),
        { idempotent: false }
      )
    );
  }

  async delete(keyId: string): Promise<void> {
    const req = create(DeleteSshKeyRequestSchema, { id: keyId });
    await this.client.control(
      'delete_ssh_key',
      o => this.client.backend.sshKeys.deleteSshKey(req, o),
      { idempotent: false }
    );
  }
}

/** `zeish.apiKeys`. User sessions only: the API refuses API-key credentials. */
export class ApiKeys {
  constructor(private readonly client: Zeish) {}

  private async send(
    method: string,
    fn: (
      o: Parameters<Parameters<Zeish['control']>[1]>[0],
      req: ProgrammaticAccessRequest
    ) => Promise<ProgrammaticAccessResponse>,
    fields: Partial<Omit<ProgrammaticAccessRequest, '$typeName' | '$unknown'>>,
    idempotent = false
  ): Promise<JsonValue> {
    const req = create(ProgrammaticAccessRequestSchema, fields);
    return decode(await this.client.control(method, o => fn(o, req), { idempotent }));
  }

  async list(): Promise<JsonObject[]> {
    return (await this.send(
      'list_api_keys',
      (o, r) => this.client.backend.access.listApiKeys(r, o),
      {},
      true
    )) as JsonObject[];
  }

  /**
   * The response is the only time the token is shown. `permissions` are names such as
   * `MACHINE_READ`; `expiresAt` is RFC 3339.
   */
  async create(
    name: string,
    permissions: string[],
    options: { expiresAt?: string } = {}
  ): Promise<JsonObject> {
    const json = payload({ name, permissions, expiresAt: options.expiresAt });
    return (await this.send(
      'create_api_key',
      (o, r) => this.client.backend.access.createApiKey(r, o),
      { json }
    )) as JsonObject;
  }

  async revoke(apiKeyId: string): Promise<void> {
    await this.send('revoke_api_key', (o, r) => this.client.backend.access.revokeApiKey(r, o), {
      apiKeyId,
    });
  }

  async listIdentityMappings(options: { provider?: string } = {}): Promise<JsonObject[]> {
    return (await this.send(
      'list_external_identity_mappings',
      (o, r) => this.client.backend.access.listExternalIdentityMappings(r, o),
      { provider: options.provider ?? '' },
      true
    )) as JsonObject[];
  }

  async createIdentityMapping(
    externalOrganizationId: string,
    externalUserId: string,
    userId: string
  ): Promise<JsonObject> {
    // `arin` is the only provider the API accepts.
    const json = payload({ provider: 'arin', externalOrganizationId, externalUserId, userId });
    return (await this.send(
      'create_external_identity_mapping',
      (o, r) => this.client.backend.access.createExternalIdentityMapping(r, o),
      { json }
    )) as JsonObject;
  }

  async deleteIdentityMapping(mappingId: string): Promise<void> {
    await this.send(
      'delete_external_identity_mapping',
      (o, r) => this.client.backend.access.deleteExternalIdentityMapping(r, o),
      { mappingId }
    );
  }
}

export interface Network {
  id: string;
  name: string;
  slug: string;
  region: string;
  createdAt: string;
}

export interface Volume {
  id: string;
  name: string;
  slug: string;
  region: string;
  sizeGb: number;
  createdAt: string;
}

export interface Region {
  id: string;
  name: string;
  location: string;
}

const network = (n?: NetworkMessage): Network => ({
  id: n?.id ?? '',
  name: n?.name ?? '',
  slug: n?.slug ?? '',
  region: n?.region ?? '',
  createdAt: n?.createdAt ?? '',
});

const volume = (v?: VolumeMessage): Volume => ({
  id: v?.id ?? '',
  name: v?.name ?? '',
  slug: v?.slug ?? '',
  region: v?.region ?? '',
  sizeGb: v?.sizeGb ?? 0,
  createdAt: v?.createdAt ?? '',
});

function atLeastOne(fields: Record<string, unknown>): void {
  if (Object.values(fields).every(v => v === undefined)) {
    throw new TypeError('nothing to update; pass at least one field');
  }
}

/** `zeish.networks`. Every network call needs the ORG_MANAGE permission. */
export class Networks {
  constructor(private readonly client: Zeish) {}

  async list(): Promise<Network[]> {
    const resp = await this.client.control(
      'list_networks',
      o => this.client.backend.resources.listNetworks(create(ListNetworksRequestSchema), o),
      { idempotent: true }
    );
    return resp.networks.map(network);
  }

  async get(networkId: string): Promise<Network> {
    const req = create(GetNetworkRequestSchema, { id: networkId });
    const resp = await this.client.control(
      'get_network',
      o => this.client.backend.resources.getNetwork(req, o),
      { idempotent: true }
    );
    return network(resp.network);
  }

  async create(name: string, region: string, options: { slug?: string } = {}): Promise<Network> {
    const input = create(NetworkInputSchema, { name, region, slug: options.slug ?? '' });
    const req = create(CreateNetworkRequestSchema, { input });
    const resp = await this.client.control(
      'create_network',
      o => this.client.backend.resources.createNetwork(req, o),
      { idempotent: false }
    );
    return network(resp.network);
  }

  async update(
    networkId: string,
    fields: { name?: string; slug?: string; region?: string }
  ): Promise<Network> {
    atLeastOne(fields);
    const req = create(UpdateNetworkRequestSchema, { id: networkId, ...fields });
    const resp = await this.client.control(
      'update_network',
      o => this.client.backend.resources.updateNetwork(req, o),
      { idempotent: false }
    );
    return network(resp.network);
  }

  async delete(networkId: string): Promise<Network> {
    const req = create(DeleteNetworkRequestSchema, { id: networkId });
    const resp = await this.client.control(
      'delete_network',
      o => this.client.backend.resources.deleteNetwork(req, o),
      { idempotent: false }
    );
    return network(resp.network);
  }
}

/** `zeish.volumes`. */
/**
 * A short-lived link to a volume as a `.tar.gz`. `GET` it with any HTTP client and no
 * credentials: the link itself authorizes the download, so treat it like a secret.
 */
export interface VolumeDownloadLink {
  url: string;
  expiresInSeconds: number;
}

export class Volumes {
  constructor(private readonly client: Zeish) {}

  async list(): Promise<Volume[]> {
    const resp = await this.client.control(
      'list_volumes',
      o => this.client.backend.resources.listVolumes(create(ListVolumesRequestSchema), o),
      { idempotent: true }
    );
    return resp.volumes.map(volume);
  }

  async get(volumeId: string): Promise<Volume> {
    const req = create(GetVolumeRequestSchema, { id: volumeId });
    const resp = await this.client.control(
      'get_volume',
      o => this.client.backend.resources.getVolume(req, o),
      { idempotent: true }
    );
    return volume(resp.volume);
  }

  async create(
    name: string,
    region: string,
    sizeGb: number,
    options: { slug?: string } = {}
  ): Promise<Volume> {
    const input = create(VolumeInputSchema, { name, region, sizeGb, slug: options.slug ?? '' });
    const req = create(CreateVolumeRequestSchema, { input });
    const resp = await this.client.control(
      'create_volume',
      o => this.client.backend.resources.createVolume(req, o),
      { idempotent: false }
    );
    return volume(resp.volume);
  }

  async update(
    volumeId: string,
    fields: { name?: string; slug?: string; region?: string; sizeGb?: number }
  ): Promise<Volume> {
    atLeastOne(fields);
    const req = create(UpdateVolumeRequestSchema, { id: volumeId, ...fields });
    const resp = await this.client.control(
      'update_volume',
      o => this.client.backend.resources.updateVolume(req, o),
      { idempotent: false }
    );
    return volume(resp.volume);
  }

  /** List a directory of a volume (decoded JSON). */
  async listFiles(volumeId: string, path = '/'): Promise<JsonValue> {
    const req = create(VolumeFilesRequestSchema, { volumeId, path });
    return decode(
      await this.client.control(
        'list_volume_directory',
        o => this.client.backend.files.listVolumeDirectory(req, o),
        { idempotent: true }
      )
    );
  }

  /** Read a text file from a volume. */
  async readFile(volumeId: string, path: string): Promise<string> {
    const req = create(VolumeFilesRequestSchema, { volumeId, path });
    const result = decode<JsonObject | null>(
      await this.client.control(
        'read_volume_file',
        o => this.client.backend.files.readVolumeFile(req, o),
        { idempotent: true }
      )
    );
    return typeof result?.content === 'string' ? result.content : '';
  }

  /** A link that downloads the whole volume as a `.tar.gz`. Needs organization manage rights. */
  async downloadLink(volumeId: string): Promise<VolumeDownloadLink> {
    const req = create(VolumeFilesRequestSchema, { volumeId });
    const body = decode<JsonObject>(
      await this.client.control(
        'create_volume_download_link',
        o => this.client.backend.files.createVolumeDownloadLink(req, o),
        { idempotent: false }
      )
    );
    return {
      url: `${this.client.options.apiUrl}${body.path as string}`,
      expiresInSeconds: Number(body.expiresInSeconds),
    };
  }

  async delete(volumeId: string): Promise<Volume> {
    const req = create(DeleteVolumeRequestSchema, { id: volumeId });
    const resp = await this.client.control(
      'delete_volume',
      o => this.client.backend.resources.deleteVolume(req, o),
      { idempotent: false }
    );
    return volume(resp.volume);
  }
}

/** `zeish.regions`. */
export class Regions {
  constructor(private readonly client: Zeish) {}

  async list(): Promise<Region[]> {
    const resp = await this.client.control(
      'list_regions',
      o => this.client.backend.resources.listRegions(create(ListRegionsRequestSchema), o),
      { idempotent: true }
    );
    return resp.regions.map(r => ({ id: r.id, name: r.name, location: r.location }));
  }
}

/**
 * `zeish.internetPolicies`: outbound access rules at the organization, template or sandbox
 * layer. A sandbox or template without a rule inherits the layer above.
 */
export class InternetPolicies {
  constructor(private readonly client: Zeish) {}

  private async send(
    method: string,
    fn: (
      o: import('./transport.js').CallOptions,
      req: InternetPolicyRequest
    ) => Promise<JsonResponse>,
    fields: Partial<Omit<InternetPolicyRequest, '$typeName' | '$unknown'>>,
    idempotent: boolean
  ): Promise<JsonValue> {
    const req = create(InternetPolicyRequestSchema, fields);
    return decode(await this.client.control(method, o => fn(o, req), { idempotent }));
  }

  list(): Promise<JsonValue> {
    return this.send(
      'list_policies',
      (o, r) => this.client.backend.policies.listPolicies(r, o),
      {},
      true
    );
  }

  /** The rule at one layer: a sandbox, a template, or (with neither) the organization. */
  async get(target: { sandboxId?: string; templateId?: string } = {}): Promise<JsonValue> {
    oneLayer(target);
    const { policies } = this.client.backend;
    if (target.sandboxId) {
      return this.send(
        'get_sandbox_policy',
        (o, r) => policies.getSandboxPolicy(r, o),
        { sandboxId: target.sandboxId },
        true
      );
    }
    if (target.templateId) {
      return this.send(
        'get_template_policy',
        (o, r) => policies.getTemplatePolicy(r, o),
        { templateId: target.templateId },
        true
      );
    }
    return this.send(
      'get_organization_policy',
      (o, r) => policies.getOrganizationPolicy(r, o),
      {},
      true
    );
  }

  /**
   * Set the rule at one layer. `policy` is an `InternetPolicy` or a JSON-serializable value;
   * `null` returns a sandbox or template to inheritance.
   */
  async set(
    policy: unknown,
    target: { sandboxId?: string; templateId?: string } = {}
  ): Promise<JsonValue> {
    oneLayer(target);
    if (policy === null && !target.sandboxId && !target.templateId) {
      throw new TypeError('the organization rule cannot be reset; pass a policy');
    }
    const json = policy === null ? 'null' : JSON.stringify(policy);
    const { policies } = this.client.backend;
    if (target.sandboxId) {
      return this.send(
        'update_sandbox_policy',
        (o, r) => policies.updateSandboxPolicy(r, o),
        { sandboxId: target.sandboxId, json },
        false
      );
    }
    if (target.templateId) {
      return this.send(
        'update_template_policy',
        (o, r) => policies.updateTemplatePolicy(r, o),
        { templateId: target.templateId, json },
        false
      );
    }
    return this.send(
      'update_organization_policy',
      (o, r) => policies.updateOrganizationPolicy(r, o),
      { json },
      false
    );
  }
}

function oneLayer(target: { sandboxId?: string; templateId?: string }): void {
  if (target.sandboxId && target.templateId) {
    throw new TypeError('pass sandboxId or templateId, not both');
  }
}
