/**
 * Zeish TypeScript SDK: microVM sandboxes for agents and RL environments.
 *
 * Generated protobuf/Connect stubs live in `./gen`; this module is the hand-written core.
 */
export {
  Templates,
  Zeish,
  type CreateTemplateOptions,
  type Ingress,
  type TemplateInfo,
  type TemplateVersion,
  type UpdateTemplateOptions,
  type ZeishClientOptions,
} from './client.js';
export { DEFAULT_API_URL, type RetryPolicy, type ZeishOptions } from './config.js';
export {
  AuthError,
  InvalidRequestError,
  NotFoundError,
  NotSupportedError,
  PathNotFoundError,
  RateLimitedError,
  ReadyTimeoutError,
  UnavailableError,
  ZeishError,
} from './errors.js';
export {
  Exec,
  ExecError,
  Terminal,
  ExecResult,
  Execution,
  type Command,
  type ExecDefaults,
  type ExecEvent,
  type ExecOptions,
  type ExecState,
  type RunOptions,
  type SignalName,
  type StartOptions,
  type StreamName,
} from './exec.js';
export {
  Artifacts,
  Files,
  type ArtifactArchive,
  type Diff,
  type FileChange,
  type FileInfo,
  type StoredArtifact,
  type WorkspaceHash,
} from './files.js';
export { PROTO_REF } from './proto-ref.js';
export {
  InternetPolicy,
  Sandbox,
  Sandboxes,
  SnapshotSource,
  TemplateSource,
  type CreateOptions,
  type DesktopAccess,
  type DesktopFork,
  type LogEntry,
  type LogPage,
  type LogRecord,
  type PreviewCode,
  type RuntimeEvent,
  type SandboxEvent,
  type SandboxInfo,
  type SnapshotInfo,
  type Source,
  type TunnelAccess,
  type UpdateOptions,
} from './sandbox.js';
export type { Backend, DataPlane } from './transport.js';
export { VERSION } from './version.js';
export {
  ApiKeys,
  InternetPolicies,
  Networks,
  Regions,
  Secrets,
  SshKeys,
  Volumes,
  type GrantTarget,
  type Network,
  type Region,
  type Volume,
  type VolumeDownloadLink,
} from './cloud.js';
export {
  Audit,
  Auth,
  Billing,
  LIMIT_NAMES,
  OrganizationLimits,
  Organizations,
  Usage,
  Support,
  type SupportFile,
  Users,
  type LimitName,
  type Limits,
} from './account.js';
export {
  Desktop,
  type ActionsResult,
  type BrowserStatus,
  type DesktopAction,
  type DesktopCapabilities,
  type DesktopScreenshot,
  type DesktopSession,
} from './desktop.js';
