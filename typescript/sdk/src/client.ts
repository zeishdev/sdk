/** `Zeish`: the entry point. */
import { create } from '@bufbuild/protobuf';
import {
  BuildContextSchema,
  CreateTemplateRequestSchema,
  DeleteTemplateRequestSchema,
  GetTemplateRequestSchema,
  IngressExposureSchema,
  ListTemplatesRequestSchema,
  ListTemplateVersionsRequestSchema,
  RevertTemplateRequestSchema,
  TemplateBuildState,
  TemplateImageState,
  TemplateInputSchema,
  TemplateSourceSchema,
  UpdateTemplateRequestSchema,
  type Template,
  type TemplateVersion as TemplateVersionMessage,
} from './gen/zeish/cloud/control/v1/templates_pb.js';
import {
  Audit,
  Auth,
  Billing,
  OrganizationLimits,
  Organizations,
  Usage,
  Support,
  Users,
} from './account.js';
import {
  ApiKeys,
  InternetPolicies,
  Networks,
  Regions,
  Secrets,
  SshKeys,
  Volumes,
} from './cloud.js';
import { authHeaders, resolveOptions, type ResolvedOptions, type ZeishOptions } from './config.js';
import type { SandboxHost } from './sandbox.js';
import { NotSupportedError } from './errors.js';
import { Sandbox, Sandboxes } from './sandbox.js';
import { call, ConnectBackend, type Backend, type CallOptions } from './transport.js';

export interface TemplateInfo {
  id: string;
  name: string;
  registryPath: string;
  cpu: number;
  memoryMb: number;
  storageGb: number;
  /**
   * For templates built from an image or Dockerfile: `pending`, `importing`, `ready` or
   * `failed` (image) and `queued`, `building`, `succeeded` or `failed` (build). Empty when
   * the template has no image or build.
   */
  imageState: string;
  imageFailureReason: string;
  buildState: string;
  buildFailureReason: string;
  /** The operating system of sandboxes from this template, such as `linux`. */
  guestOs: string;
}

function templateInfo(t: Template): TemplateInfo {
  return {
    id: t.id,
    name: t.name,
    registryPath: t.registryPath,
    cpu: t.cpuCores,
    memoryMb: t.memoryMb,
    storageGb: t.storageGb,
    imageState: t.image?.state ? TemplateImageState[t.image.state].toLowerCase() : '',
    imageFailureReason: t.image?.failureReason ?? '',
    buildState: t.build?.state ? TemplateBuildState[t.build.state].toLowerCase() : '',
    buildFailureReason: t.build?.failureReason ?? '',
    guestOs: t.guestOs,
  };
}

/** A port a template exposes by default. */
export interface Ingress {
  internalPort: number;
  externalPort?: number;
  /** `tcp` (default) or `udp`. */
  protocol?: string;
  /** `org` (default) or `public`. */
  access?: string;
}

export interface TemplateVersion {
  id: string;
  templateId: string;
  versionNumber: number;
  name: string;
  changeType: string;
  createdAt: string;
}

const templateVersion = (v: TemplateVersionMessage): TemplateVersion => ({
  id: v.id,
  templateId: v.templateId,
  versionNumber: v.versionNumber,
  name: v.name,
  changeType: v.changeType,
  createdAt: v.createdAt,
});

const ingressMessage = (i: Ingress) =>
  create(IngressExposureSchema, {
    mode: 'raw_l4',
    protocol: i.protocol ?? 'tcp',
    internalPort: i.internalPort,
    externalPort: i.externalPort ?? 0,
    accessPolicy: i.access ?? 'org',
  });

export interface TemplateFields {
  description?: string;
  registryPath?: string;
  cpuCores?: number;
  memoryMb?: number;
  storageGb?: number;
  iconUrl?: string;
  public?: boolean;
}

export interface CreateTemplateOptions extends TemplateFields {
  /** Build from an OCI image reference (a tag or digest). */
  image?: string;
  /** Build from a Dockerfile context: a git URL (optionally `#ref:subdir`) or tarball URL. */
  buildContext?: string;
  dockerfile?: string;
  buildTarget?: string;
  buildArgs?: Record<string, string>;
  ingress?: Ingress[];
  sourceTemplateId?: string;
}

export interface UpdateTemplateOptions extends TemplateFields {
  name?: string;
  /** Replaces the default ports; an empty array clears them. */
  ingress?: Ingress[];
}

/** `zeish.templates`. */
export class Templates {
  constructor(private readonly client: Zeish) {}

  async get(templateId: string): Promise<TemplateInfo> {
    const resp = await this.client.control(
      'get_template',
      o =>
        this.client.backend.templates.getTemplate(
          create(GetTemplateRequestSchema, { id: templateId }),
          o
        ),
      { idempotent: true }
    );
    return templateInfo(resp.template!);
  }

  async list(options: { scope?: string } = {}): Promise<TemplateInfo[]> {
    const resp = await this.client.control(
      'list_templates',
      o =>
        this.client.backend.templates.listTemplates(
          create(ListTemplatesRequestSchema, { scope: options.scope ?? '' }),
          o
        ),
      { idempotent: true }
    );
    return resp.templates.map(templateInfo);
  }

  /**
   * Create a template from an OCI image (`image`), a Dockerfile build context
   * (`buildContext`) or a `registryPath`. With an image or build context the call is
   * idempotent on the resolved digest; poll `get` until the image is ready.
   */
  async create(name?: string, options: CreateTemplateOptions = {}): Promise<TemplateInfo> {
    if (options.image && options.buildContext) {
      throw new TypeError('pass image or buildContext, not both');
    }
    if (!options.image && !options.buildContext && !(name && options.registryPath)) {
      throw new TypeError('name and registryPath are required without image or buildContext');
    }
    const input = create(TemplateInputSchema, {
      name,
      description: options.description,
      registryPath: options.registryPath,
      cpuCores: options.cpuCores,
      memoryMb: options.memoryMb,
      storageGb: options.storageGb,
      iconUrl: options.iconUrl,
      isPublic: options.public,
      sourceTemplateId: options.sourceTemplateId,
      ingress: (options.ingress ?? []).map(ingressMessage),
    });
    const source = options.image
      ? create(TemplateSourceSchema, {
          source: { case: 'ociImageRef', value: options.image },
        })
      : options.buildContext
        ? create(TemplateSourceSchema, {
            source: {
              case: 'buildContext',
              value: create(BuildContextSchema, {
                contextUrl: options.buildContext,
                dockerfile: options.dockerfile,
                target: options.buildTarget,
                buildArgs: options.buildArgs,
              }),
            },
          })
        : undefined;
    const req = create(CreateTemplateRequestSchema, { input, source });
    const resp = await this.client.control(
      'create_template',
      o => this.client.backend.templates.createTemplate(req, o),
      { idempotent: false }
    );
    return templateInfo(resp.template!);
  }

  async update(templateId: string, options: UpdateTemplateOptions): Promise<TemplateInfo> {
    const { ingress, ...fields } = options;
    if (ingress === undefined && Object.values(fields).every(v => v === undefined)) {
      throw new TypeError('nothing to update; pass at least one field');
    }
    const req = create(UpdateTemplateRequestSchema, {
      id: templateId,
      name: fields.name,
      description: fields.description,
      registryPath: fields.registryPath,
      cpuCores: fields.cpuCores,
      memoryMb: fields.memoryMb,
      storageGb: fields.storageGb,
      iconUrl: fields.iconUrl,
      isPublic: fields.public,
      ingress: (ingress ?? []).map(ingressMessage),
      setIngress: ingress !== undefined,
    });
    const resp = await this.client.control(
      'update_template',
      o => this.client.backend.templates.updateTemplate(req, o),
      { idempotent: false }
    );
    return templateInfo(resp.template!);
  }

  async delete(templateId: string): Promise<TemplateInfo> {
    const req = create(DeleteTemplateRequestSchema, { id: templateId });
    const resp = await this.client.control(
      'delete_template',
      o => this.client.backend.templates.deleteTemplate(req, o),
      { idempotent: false }
    );
    return templateInfo(resp.template!);
  }

  async versions(templateId: string): Promise<TemplateVersion[]> {
    const req = create(ListTemplateVersionsRequestSchema, { id: templateId });
    const resp = await this.client.control(
      'list_template_versions',
      o => this.client.backend.templates.listTemplateVersions(req, o),
      { idempotent: true }
    );
    return resp.versions.map(templateVersion);
  }

  async revert(templateId: string, versionId: string): Promise<TemplateInfo> {
    const req = create(RevertTemplateRequestSchema, { id: templateId, versionId });
    const resp = await this.client.control(
      'revert_template',
      o => this.client.backend.templates.revertTemplate(req, o),
      { idempotent: false }
    );
    return templateInfo(resp.template!);
  }

  /**
   * Template from an OCI image ref, cached by digest.
   *
   * HOOK(P1-3): `CreateTemplate{source.oci_image_ref}`; poll `Template.image.state` to
   * READY when waiting, and expose the image's WorkingDir/Env/User as exec defaults.
   */
  async fromImage(image: string, _options: { wait?: boolean } = {}): Promise<TemplateInfo> {
    throw new NotSupportedError(
      `templates from OCI images (P1-3) are not served yet; create a template for '${image}' ` +
        'in the dashboard and pass its id'
    );
  }
}

export interface ZeishClientOptions extends ZeishOptions {
  /** Replace the wire layer (tests and fakes). */
  backend?: Backend;
}

/**
 * Zeish client.
 *
 * ```ts
 * await using zeish = new Zeish();
 * const sb = await zeish.sandboxes.create({ template: "tmpl_..." });
 * console.log((await sb.exec.run("uname -a")).stdout);
 * ```
 */
export class Zeish implements SandboxHost {
  readonly options: ResolvedOptions;
  readonly backend: Backend;
  readonly sandboxes: Sandboxes;
  readonly templates: Templates;
  readonly secrets: Secrets;
  readonly sshKeys: SshKeys;
  readonly apiKeys: ApiKeys;
  readonly networks: Networks;
  readonly volumes: Volumes;
  readonly regions: Regions;
  readonly internetPolicies: InternetPolicies;
  readonly organizations: Organizations;
  readonly usage: Usage;
  readonly billing: Billing;
  readonly limits: OrganizationLimits;
  readonly audit: Audit;
  readonly users: Users;
  readonly support: Support;
  readonly auth: Auth;
  private readonly ephemeral = new Map<string, Sandbox>();

  constructor(options: ZeishClientOptions = {}) {
    const { backend, ...rest } = options;
    this.options = resolveOptions(rest);
    this.backend = backend ?? new ConnectBackend(this.options);
    this.sandboxes = new Sandboxes(this);
    this.templates = new Templates(this);
    this.secrets = new Secrets(this);
    this.sshKeys = new SshKeys(this);
    this.apiKeys = new ApiKeys(this);
    this.networks = new Networks(this);
    this.volumes = new Volumes(this);
    this.regions = new Regions(this);
    this.internetPolicies = new InternetPolicies(this);
    this.organizations = new Organizations(this);
    this.usage = new Usage(this);
    this.billing = new Billing(this);
    this.limits = new OrganizationLimits(this);
    this.audit = new Audit(this);
    this.users = new Users(this);
    this.support = new Support(this);
    this.auth = new Auth(this);
  }

  async [Symbol.asyncDispose](): Promise<void> {
    await this.close();
  }

  /** Destroy ephemeral sandboxes this client created, then close connections. */
  async close(): Promise<void> {
    await Promise.allSettled([...this.ephemeral.values()].map(sb => sb.destroy()));
    await this.backend.close();
  }

  /** @internal */
  track(sandbox: Sandbox, options: { ephemeral?: boolean } = {}): Sandbox {
    if (options.ephemeral) this.ephemeral.set(sandbox.id, sandbox);
    return sandbox;
  }

  /** @internal */
  forget(sandboxId: string): void {
    this.ephemeral.delete(sandboxId);
  }

  /** @internal One unary control-plane call: auth headers, retry policy, error translation. */
  control<T>(
    context: string,
    fn: (options: CallOptions) => Promise<T>,
    opts: { idempotent: boolean; timeoutMs?: number; headers?: Record<string, string> }
  ): Promise<T> {
    const callOptions: CallOptions = {
      headers: { ...authHeaders(this.options), ...opts.headers },
      timeoutMs: opts.timeoutMs ?? this.options.requestTimeoutMs,
    };
    return call(() => fn(callOptions), this.options, { idempotent: opts.idempotent, context });
  }
}
