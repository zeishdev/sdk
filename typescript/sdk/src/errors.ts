/** Errors raised by the SDK. Wire errors are translated once, here. */
import { Code, ConnectError } from '@connectrpc/connect';

/** Base class for every SDK error. `code` is the Connect/gRPC code name, snake_case. */
export class ZeishError extends Error {
  readonly code: string;
  constructor(message: string, options: { code?: string; cause?: unknown } = {}) {
    super(message, options.cause === undefined ? undefined : { cause: options.cause });
    this.name = new.target.name;
    this.code = options.code ?? 'unknown';
  }
}

/** The API key or data-plane token was missing, invalid or not permitted. */
export class AuthError extends ZeishError {}
/** The sandbox, snapshot, template or path does not exist. */
export class NotFoundError extends ZeishError {}
/** A remote path (file or directory inside a sandbox) does not exist. */
export class PathNotFoundError extends NotFoundError {}
/** The server rejected the request's arguments or the resource's state. */
export class InvalidRequestError extends ZeishError {}
/** The organization hit a rate, concurrency or quota limit. */
export class RateLimitedError extends ZeishError {}
/** A transient failure that survived every retry. */
export class UnavailableError extends ZeishError {}

/** The feature needs a server API that this region doesn't serve yet. */
export class NotSupportedError extends ZeishError {
  constructor(message: string, options: { cause?: unknown } = {}) {
    super(message, { code: 'unimplemented', ...options });
  }
}

/** The sandbox didn't become usable within `readyTimeoutMs`. */
export class ReadyTimeoutError extends ZeishError {
  constructor(message: string) {
    super(message, { code: 'deadline_exceeded' });
  }
}

/** Connect/gRPC code name in snake_case ("deadline_exceeded"). */
export function codeName(code: Code): string {
  const name = Code[code] ?? 'Unknown';
  return name.replace(/([a-z])([A-Z])/g, '$1_$2').toLowerCase();
}

type Factory = new (message: string, options?: { code?: string; cause?: unknown }) => ZeishError;

const BY_CODE: Partial<Record<Code, Factory>> = {
  [Code.Unauthenticated]: AuthError,
  [Code.PermissionDenied]: AuthError,
  [Code.NotFound]: NotFoundError,
  [Code.InvalidArgument]: InvalidRequestError,
  [Code.FailedPrecondition]: InvalidRequestError,
  [Code.AlreadyExists]: InvalidRequestError,
  [Code.OutOfRange]: InvalidRequestError,
  [Code.ResourceExhausted]: RateLimitedError,
  [Code.Unavailable]: UnavailableError,
  [Code.DeadlineExceeded]: UnavailableError,
};

/** Map a Connect/gRPC error (or anything thrown by the transport) to the SDK's errors. */
export function translate(error: unknown, context = ''): ZeishError {
  if (error instanceof ZeishError) return error;
  const err = ConnectError.from(error);
  const message = context ? `${context}: ${err.rawMessage}` : err.rawMessage;
  if (err.code === Code.Unimplemented) return new NotSupportedError(message, { cause: err });
  const Cls = BY_CODE[err.code] ?? ZeishError;
  return new Cls(message, { code: codeName(err.code), cause: err });
}
