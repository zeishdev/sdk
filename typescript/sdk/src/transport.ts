/**
 * Wire layer: Connect clients for both planes, plus the retry/translate helper.
 *
 * The control plane is Connect at `{apiUrl}/rpc`. The data plane is gRPC over HTTP/2 to
 * sandboxd (tonic) through proxyd. One generated stub set and one runtime serve both.
 *
 * `Backend` is the seam the conformance fake plugs into; nothing above this module
 * touches transports.
 */
import { ConnectError, createClient, type Client } from '@connectrpc/connect';
import {
  createConnectTransport,
  createGrpcTransport,
  Http2SessionManager,
} from '@connectrpc/connect-node';
import { DesktopService } from './gen/zeish/desktop/v1/desktop_pb.js';
import { EventService } from './gen/zeish/events/v1/events_pb.js';
import { InternetPoliciesService } from './gen/zeish/cloud/control/v1/internet_policy_pb.js';
import { AuditService } from './gen/zeish/cloud/control/v1/audit_pb.js';
import { AuthService } from './gen/zeish/cloud/control/v1/auth_pb.js';
import { BillingService } from './gen/zeish/cloud/control/v1/billing_pb.js';
import { FilesService } from './gen/zeish/cloud/control/v1/files_pb.js';
import { LimitsService } from './gen/zeish/cloud/control/v1/limits_pb.js';
import { OrganizationsService } from './gen/zeish/cloud/control/v1/organizations_pb.js';
import { UsageService } from './gen/zeish/cloud/control/v1/usage_pb.js';
import { SupportService } from './gen/zeish/cloud/control/v1/support_pb.js';
import { UsersService } from './gen/zeish/cloud/control/v1/users_pb.js';
import { ProgrammaticAccessService } from './gen/zeish/cloud/control/v1/programmatic_access_pb.js';
import { ResourceService } from './gen/zeish/cloud/control/v1/resources_pb.js';
import { SecretsService } from './gen/zeish/cloud/control/v1/secrets_pb.js';
import { SshKeysService } from './gen/zeish/cloud/control/v1/ssh_keys_pb.js';
import { TemplateService } from './gen/zeish/cloud/control/v1/templates_pb.js';
import { SandboxControlService } from './gen/zeish/sandbox/control/v1/control_pb.js';
import { SandboxDataService } from './gen/zeish/sandbox/data/v1/data_pb.js';
import { ExecService } from './gen/zeish/sandbox/exec/v1/exec_pb.js';
import { codeName, translate } from './errors.js';
import { RETRY_CODES, RETRY_KEYED, RETRY_SAFE } from './spec.js';
import type { ResolvedOptions } from './config.js';

/** Per-call options every client method accepts. */
export interface CallOptions {
  headers?: Record<string, string>;
  timeoutMs?: number;
}

export type ControlApi = Pick<
  Client<typeof SandboxControlService>,
  | 'createSandbox'
  | 'getSandbox'
  | 'listSandboxes'
  | 'deleteSandbox'
  | 'cloneSandbox'
  | 'startSandbox'
  | 'stopSandbox'
  | 'pauseSandbox'
  | 'resumeSandbox'
  | 'getSandboxAccess'
  | 'createSnapshot'
  | 'listSnapshots'
  | 'deleteSnapshot'
  | 'killSandbox'
  | 'getTerminalUrl'
  | 'createPreviewCode'
  | 'sharePort'
  | 'listLogs'
  | 'listEvents'
  | 'updateSandbox'
  | 'syncSshKeys'
  | 'addPort'
  | 'queryLogs'
  | 'getMetrics'
  | 'createTunnelAccess'
  | 'createDesktopAccess'
  | 'openDesktopFork'
  | 'closeDesktopFork'
>;
export type TemplatesApi = Pick<
  Client<typeof TemplateService>,
  | 'getTemplate'
  | 'listTemplates'
  | 'createTemplate'
  | 'updateTemplate'
  | 'deleteTemplate'
  | 'listTemplateVersions'
  | 'revertTemplate'
>;
export type PoliciesApi = Client<typeof InternetPoliciesService>;
export type FilesApi = Client<typeof FilesService>;
export type SecretsApi = Client<typeof SecretsService>;
export type SshKeysApi = Client<typeof SshKeysService>;
export type AccessApi = Client<typeof ProgrammaticAccessService>;
export type ResourcesApi = Client<typeof ResourceService>;
export type OrganizationsApi = Client<typeof OrganizationsService>;
export type UsageApi = Client<typeof UsageService>;
export type BillingApi = Client<typeof BillingService>;
export type LimitsApi = Client<typeof LimitsService>;
export type AuditApi = Client<typeof AuditService>;
export type UsersApi = Client<typeof UsersService>;
export type AuthApi = Client<typeof AuthService>;
export type SupportApi = Pick<
  Client<typeof SupportService>,
  | 'listTickets'
  | 'getTicket'
  | 'createTicket'
  | 'replyTicket'
  | 'resolveTicket'
  | 'uploadAttachment'
  | 'downloadAttachment'
>;
export type ExecApi = Pick<
  Client<typeof ExecService>,
  'run' | 'start' | 'attach' | 'get' | 'list' | 'wait' | 'sendInput' | 'signal' | 'openTerminal'
>;
export type DesktopApi = Client<typeof DesktopService>;
export type EventsApi = Pick<Client<typeof EventService>, 'watchEvents'>;
export type DataApi = Pick<
  Client<typeof SandboxDataService>,
  | 'readFileStream'
  | 'writeFileStream'
  | 'listDirectory'
  | 'statPath'
  | 'makeDirectory'
  | 'removePath'
  | 'renamePath'
  | 'getWorkspaceChangesHash'
  | 'getDiff'
  | 'batchGetDiff'
  | 'listArtifacts'
  | 'persistArtifacts'
  | 'restoreArtifacts'
  | 'listStoredArtifacts'
>;

export interface DataPlane {
  exec: ExecApi;
  data: DataApi;
  events: EventsApi;
  desktop: DesktopApi;
}

export interface Backend {
  control: ControlApi;
  templates: TemplatesApi;
  policies: PoliciesApi;
  secrets: SecretsApi;
  sshKeys: SshKeysApi;
  access: AccessApi;
  resources: ResourcesApi;
  files: FilesApi;
  organizations: OrganizationsApi;
  usage: UsageApi;
  billing: BillingApi;
  limits: LimitsApi;
  audit: AuditApi;
  users: UsersApi;
  auth: AuthApi;
  support: SupportApi;
  dataPlane(sandboxRpcUrl: string): DataPlane;
  close(): Promise<void>;
}

// How much the sandbox may send before it has to wait for us. The default of 64 KiB allows
// only 64 KiB per round trip, which makes downloads from far away very slow.
const RECEIVE_WINDOW = 2 << 20;
// In MB, for all streams of a connection. At its limit, Node stops reading the whole
// connection, so that streams nobody reads would block all others. The default is 10.
const RECEIVE_MEMORY = 256;

/** Sets the receive window of the connection too; `settings` covers only its streams. */
class SessionManager extends Http2SessionManager {
  override async request(...args: Parameters<Http2SessionManager['request']>) {
    const stream = await super.request(...args);
    stream.session?.setLocalWindowSize(RECEIVE_WINDOW);
    return stream;
  }
}

/** Real backend over connect-es and node http/http2. */
export class ConnectBackend implements Backend {
  readonly control: ControlApi;
  readonly templates: TemplatesApi;
  readonly policies: PoliciesApi;
  readonly secrets: SecretsApi;
  readonly sshKeys: SshKeysApi;
  readonly access: AccessApi;
  readonly resources: ResourcesApi;
  readonly files: FilesApi;
  readonly organizations: OrganizationsApi;
  readonly usage: UsageApi;
  readonly billing: BillingApi;
  readonly limits: LimitsApi;
  readonly audit: AuditApi;
  readonly users: UsersApi;
  readonly auth: AuthApi;
  readonly support: SupportApi;
  private readonly planes = new Map<string, DataPlane>();

  constructor(private readonly options: ResolvedOptions) {
    const transport = createConnectTransport({
      baseUrl: `${options.apiUrl}/rpc`,
      httpVersion: '1.1',
    });
    this.control = createClient(SandboxControlService, transport);
    this.templates = createClient(TemplateService, transport);
    this.policies = createClient(InternetPoliciesService, transport);
    this.secrets = createClient(SecretsService, transport);
    this.sshKeys = createClient(SshKeysService, transport);
    this.access = createClient(ProgrammaticAccessService, transport);
    this.resources = createClient(ResourceService, transport);
    this.files = createClient(FilesService, transport);
    this.organizations = createClient(OrganizationsService, transport);
    this.usage = createClient(UsageService, transport);
    this.billing = createClient(BillingService, transport);
    this.limits = createClient(LimitsService, transport);
    this.audit = createClient(AuditService, transport);
    this.users = createClient(UsersService, transport);
    this.auth = createClient(AuthService, transport);
    this.support = createClient(SupportService, transport);
  }

  dataPlane(sandboxRpcUrl: string): DataPlane {
    let plane = this.planes.get(sandboxRpcUrl);
    if (!plane) {
      // gRPC needs HTTP/2: connect-node uses prior knowledge for http:// and ALPN for TLS.
      // tonic doesn't accept compressed requests unless configured to, so send none.
      const transport = createGrpcTransport({
        baseUrl: sandboxRpcUrl,
        sessionManager: new SessionManager(sandboxRpcUrl, undefined, {
          settings: { initialWindowSize: RECEIVE_WINDOW },
          maxSessionMemory: RECEIVE_MEMORY,
          ...(this.options.sandboxRpcCa && { ca: this.options.sandboxRpcCa }),
        }),
      });
      plane = {
        exec: createClient(ExecService, transport),
        data: createClient(SandboxDataService, transport),
        events: createClient(EventService, transport),
        desktop: createClient(DesktopService, transport),
      };
      this.planes.set(sandboxRpcUrl, plane);
    }
    return plane;
  }

  async close(): Promise<void> {
    // connect-node keeps no pooled state beyond node's own agents; sessions are closed
    // when idle. Dropping references is enough.
    this.planes.clear();
  }
}

const isRepeatable = (rpc: string) => RETRY_SAFE.has(rpc) || RETRY_KEYED.has(rpc);

/**
 * Run one unary call with the SDK retry policy; throw translated errors.
 *
 * `context` names the RPC, and `sdks/spec/spec.json` says which RPCs are safe to repeat: a
 * lost response to any other could make it run twice. `retry: false` is for a request that
 * makes an otherwise safe RPC unsafe.
 */
export async function call<T>(
  fn: () => Promise<T>,
  options: ResolvedOptions,
  opts: { context: string; retry?: boolean }
): Promise<T> {
  const policy = options.retry;
  const retry = (opts.retry ?? true) && isRepeatable(opts.context);
  for (let attempt = 1; ; attempt++) {
    try {
      return await fn();
    } catch (error) {
      const err = ConnectError.from(error);
      if (!retry || !RETRY_CODES.has(codeName(err.code)) || attempt >= policy.attempts) {
        throw translate(err, opts.context);
      }
      await sleep(backoffMs(attempt, options));
    }
  }
}

export function backoffMs(attempt: number, options: ResolvedOptions): number {
  const cap = Math.min(
    options.retry.maxBackoffMs,
    options.retry.initialBackoffMs * 2 ** (attempt - 1)
  );
  return cap / 2 + Math.random() * (cap / 2);
}

export const sleep = (ms: number): Promise<void> => new Promise(resolve => setTimeout(resolve, ms));
