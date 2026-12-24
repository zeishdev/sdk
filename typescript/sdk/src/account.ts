/**
 * Account APIs: organizations, usage, billing, limits, audit log, the current user and
 * permission checks.
 *
 * Most of these services answer with free-form JSON, returned as plain values. The
 * organization is taken from the credential, so no method asks for one.
 */
import { readFile } from 'node:fs/promises';
import { basename } from 'node:path';
import { create, toJson, type JsonObject } from '@bufbuild/protobuf';
import { AuditRequestSchema } from './gen/zeish/cloud/control/v1/audit_pb.js';
import { AuthRequestSchema } from './gen/zeish/cloud/control/v1/auth_pb.js';
import {
  BillingRequestSchema,
  type BillingRequest,
} from './gen/zeish/cloud/control/v1/billing_pb.js';
import {
  GetOrganizationLimitsRequestSchema,
  OrganizationLimitsSchema,
  UpdateOrganizationLimitsRequestSchema,
} from './gen/zeish/cloud/control/v1/limits_pb.js';
import {
  OrganizationsRequestSchema,
  type OrganizationsRequest,
} from './gen/zeish/cloud/control/v1/organizations_pb.js';
import {
  DownloadSupportAttachmentRequestSchema,
  SupportRequestSchema,
  UploadSupportAttachmentRequestSchema,
  type SupportRequest,
} from './gen/zeish/cloud/control/v1/support_pb.js';
import { UsageRequestSchema, type UsageRequest } from './gen/zeish/cloud/control/v1/usage_pb.js';
import { GetCurrentUserRequestSchema } from './gen/zeish/cloud/control/v1/users_pb.js';
import type { Zeish } from './client.js';
import { decode, payload } from './cloud.js';

type Fields<T> = Partial<Omit<T, '$typeName' | '$unknown'>>;

/** `zeish.organizations`. Listing organizations needs a user session; API keys are rejected. */
export class Organizations {
  constructor(private readonly client: Zeish) {}

  private async send<T = JsonObject>(
    method: string,
    fn: (o: import('./transport.js').CallOptions, req: OrganizationsRequest) => Promise<unknown>,
    fields: Fields<OrganizationsRequest> = {},
    idempotent = false
  ): Promise<T> {
    const req = create(OrganizationsRequestSchema, fields);
    return decode<T>((await this.client.control(method, o => fn(o, req), { idempotent })) as never);
  }

  list(): Promise<JsonObject[]> {
    return this.send(
      'list_organizations',
      (o, r) => this.client.backend.organizations.listOrganizations(r, o),
      {},
      true
    );
  }
  members(): Promise<JsonObject[]> {
    return this.send(
      'list_members',
      (o, r) => this.client.backend.organizations.listMembers(r, o),
      {},
      true
    );
  }
  roles(): Promise<JsonObject[]> {
    return this.send(
      'list_roles',
      (o, r) => this.client.backend.organizations.listRoles(r, o),
      {},
      true
    );
  }
  invites(): Promise<JsonObject[]> {
    return this.send(
      'list_invites',
      (o, r) => this.client.backend.organizations.listInvites(r, o),
      {},
      true
    );
  }
  invite(email: string, roleId: string): Promise<JsonObject> {
    const json = payload({ email, roleId });
    return this.send(
      'invite_member',
      (o, r) => this.client.backend.organizations.inviteMember(r, o),
      { json }
    );
  }
  async cancelInvite(inviteId: string): Promise<void> {
    await this.send(
      'cancel_invite',
      (o, r) => this.client.backend.organizations.cancelInvite(r, o),
      { resourceId: inviteId }
    );
  }
  async removeMember(memberId: string): Promise<void> {
    await this.send(
      'remove_member',
      (o, r) => this.client.backend.organizations.removeMember(r, o),
      { resourceId: memberId }
    );
  }
  acceptInvite(token: string): Promise<JsonObject> {
    return this.send(
      'accept_invite',
      (o, r) => this.client.backend.organizations.acceptInvite(r, o),
      { token }
    );
  }
}

/** `zeish.usage`. */
export class Usage {
  constructor(private readonly client: Zeish) {}

  private async send(
    method: string,
    fn: (o: import('./transport.js').CallOptions, req: UsageRequest) => Promise<unknown>,
    fields: Fields<UsageRequest>
  ): Promise<JsonObject> {
    const req = create(UsageRequestSchema, fields);
    return decode(
      (await this.client.control(method, o => fn(o, req), { idempotent: true })) as never
    );
  }

  /** Organization totals. */
  organization(): Promise<JsonObject> {
    return this.send(
      'get_organization_usage',
      (o, r) => this.client.backend.usage.getOrganizationUsage(r, o),
      {}
    );
  }

  /** Per-sandbox usage across the organization. */
  sandboxes(
    options: { page?: number; pageSize?: number; state?: string } = {}
  ): Promise<JsonObject> {
    return this.send(
      'get_organization_sandbox_usage',
      (o, r) => this.client.backend.usage.getOrganizationSandboxUsage(r, o),
      options
    );
  }

  /** Usage of one sandbox; `from` and `to` are RFC 3339. */
  sandbox(sandboxId: string, options: { from?: string; to?: string } = {}): Promise<JsonObject> {
    return this.send(
      'get_sandbox_usage',
      (o, r) => this.client.backend.usage.getSandboxUsage(r, o),
      { sandboxId, ...options }
    );
  }

  /** When one sandbox was in each state, oldest first; `from` and `to` are RFC 3339. */
  stateHistory(
    sandboxId: string,
    options: { from?: string; to?: string } = {}
  ): Promise<JsonObject> {
    return this.send(
      'get_sandbox_state_history',
      (o, r) => this.client.backend.usage.getSandboxStateHistory(r, o),
      { sandboxId, ...options }
    );
  }
}

/**
 * `zeish.billing`. Nothing is charged by this client: checkout returns a URL to complete
 * in a browser.
 */
export class Billing {
  constructor(private readonly client: Zeish) {}

  private async send<T = JsonObject>(
    method: string,
    fn: (o: import('./transport.js').CallOptions, req: BillingRequest) => Promise<unknown>,
    fields: Fields<BillingRequest> = {},
    idempotent = true
  ): Promise<T> {
    const req = create(BillingRequestSchema, fields);
    return decode<T>((await this.client.control(method, o => fn(o, req), { idempotent })) as never);
  }

  usage(options: { from?: string; to?: string } = {}): Promise<JsonObject> {
    return this.send('get_usage', (o, r) => this.client.backend.billing.getUsage(r, o), options);
  }
  estimate(): Promise<JsonObject> {
    return this.send('get_estimate', (o, r) => this.client.backend.billing.getEstimate(r, o));
  }
  /** `{ organizationId, invoices: [...] }`. */
  invoices(): Promise<JsonObject> {
    return this.send('list_invoices', (o, r) => this.client.backend.billing.listInvoices(r, o));
  }
  invoice(invoiceId: string): Promise<JsonObject> {
    return this.send('get_invoice', (o, r) => this.client.backend.billing.getInvoice(r, o), {
      invoiceId,
    });
  }
  pricing(): Promise<JsonObject> {
    return this.send('get_pricing', (o, r) => this.client.backend.billing.getPricing(r, o));
  }
  status(): Promise<JsonObject> {
    return this.send('get_status', (o, r) => this.client.backend.billing.getStatus(r, o));
  }
  credits(): Promise<JsonObject> {
    return this.send('get_credits', (o, r) => this.client.backend.billing.getCredits(r, o));
  }
  /** Metering health (needs BILLING_MANAGE). */
  health(): Promise<JsonObject> {
    return this.send('get_health', (o, r) => this.client.backend.billing.getHealth(r, o));
  }
  /** A billing portal URL. */
  portalSession(options: { returnUrl?: string } = {}): Promise<JsonObject> {
    return this.send(
      'create_portal_session',
      (o, r) => this.client.backend.billing.createPortalSession(r, o),
      options,
      false
    );
  }
  /** A checkout URL for a plan. Nothing is charged until it is completed. */
  checkoutSession(
    planId: string,
    options: { successUrl?: string; cancelUrl?: string } = {}
  ): Promise<JsonObject> {
    return this.send(
      'create_checkout_session',
      (o, r) => this.client.backend.billing.createCheckoutSession(r, o),
      { planId, ...options },
      false
    );
  }
  redeemCoupon(code: string): Promise<JsonObject> {
    return this.send(
      'redeem_coupon',
      (o, r) => this.client.backend.billing.redeemCoupon(r, o),
      { code },
      false
    );
  }
}

export const LIMIT_NAMES = [
  'maxSandboxes',
  'maxCpuCores',
  'maxMemoryMb',
  'maxRequestsPerMinute',
  'maxMonthlyRequests',
  'maxConcurrentEpisodes',
  'maxCreatesPerSecond',
  'maxQueuedCreates',
  'maxVolumes',
  'maxStorageGb',
] as const;
export type LimitName = (typeof LIMIT_NAMES)[number];
export type Limits = { [K in LimitName]?: number } & { organizationId: string };

const limits = (message: unknown): Limits =>
  toJson(OrganizationLimitsSchema, message as never) as unknown as Limits;

/** `zeish.limits`. A limit that is not set is absent from the result. */
export class OrganizationLimits {
  constructor(private readonly client: Zeish) {}

  async get(): Promise<Limits> {
    const resp = await this.client.control(
      'get_organization_limits',
      o =>
        this.client.backend.limits.getOrganizationLimits(
          create(GetOrganizationLimitsRequestSchema),
          o
        ),
      { idempotent: true }
    );
    return limits(resp.limits);
  }

  /** Set limits by name and remove others with `clear`. */
  async update(options: {
    set?: { [K in LimitName]?: number };
    clear?: LimitName[];
  }): Promise<Limits> {
    const fields: Record<string, unknown> = {};
    for (const [name, value] of Object.entries(options.set ?? {})) {
      if (!(LIMIT_NAMES as readonly string[]).includes(name)) {
        throw new TypeError(`unknown limit '${name}'; choose from ${LIMIT_NAMES.join(', ')}`);
      }
      if (value !== undefined) fields[name] = value;
    }
    for (const name of options.clear ?? []) {
      if (!(LIMIT_NAMES as readonly string[]).includes(name)) {
        throw new TypeError(`unknown limit '${name}'; choose from ${LIMIT_NAMES.join(', ')}`);
      }
      if (name in fields) throw new TypeError(`${name} is both set and cleared`);
      fields[`clear${name[0].toUpperCase()}${name.slice(1)}`] = true;
    }
    if (Object.keys(fields).length === 0) {
      throw new TypeError('nothing to update; pass at least one field');
    }
    const req = create(UpdateOrganizationLimitsRequestSchema, fields);
    const resp = await this.client.control(
      'update_organization_limits',
      o => this.client.backend.limits.updateOrganizationLimits(req, o),
      { idempotent: false }
    );
    return limits(resp.limits);
  }
}

/** `zeish.audit`. */
export class Audit {
  constructor(private readonly client: Zeish) {}

  async logs(options: { limit?: number; offset?: number } = {}): Promise<JsonObject[]> {
    const req = create(AuditRequestSchema, {
      limit: options.limit ?? 0,
      offset: options.offset ?? 0,
    });
    return decode(
      (await this.client.control('get_logs', o => this.client.backend.audit.getLogs(req, o), {
        idempotent: true,
      })) as never
    );
  }
}

/** `zeish.users`. */
export class Users {
  constructor(private readonly client: Zeish) {}

  /** The user the credential belongs to. */
  async current(): Promise<JsonObject> {
    return decode(
      (await this.client.control(
        'get_current_user',
        o => this.client.backend.users.getCurrentUser(create(GetCurrentUserRequestSchema), o),
        { idempotent: true }
      )) as never
    );
  }
}

/** `zeish.auth`. */
export class Auth {
  constructor(private readonly client: Zeish) {}

  /** The permissions the credential holds in its organization. */
  async checkPermissions(): Promise<JsonObject> {
    return decode(
      (await this.client.control(
        'check_permissions',
        o => this.client.backend.auth.checkPermissions(create(AuthRequestSchema), o),
        { idempotent: true }
      )) as never
    );
  }
}

/** A downloaded support attachment. */
export interface SupportFile {
  fileName: string;
  contentType: string;
  content: Uint8Array;
}

/** `zeish.support`: support tickets, scoped to the signed-in user (staff tooling is not part of the SDK). */
export class Support {
  constructor(private readonly client: Zeish) {}

  private async ticket(
    method: 'listTickets' | 'getTicket' | 'createTicket' | 'replyTicket' | 'resolveTicket',
    context: string,
    idempotent: boolean,
    fields: Fields<SupportRequest> = {}
  ): Promise<JsonObject> {
    return decode(
      (await this.client.control(
        context,
        o => this.client.backend.support[method](create(SupportRequestSchema, fields), o),
        { idempotent }
      )) as never
    );
  }

  /** Your tickets (the server wraps them as `{ tickets: [...] }`). */
  async list(): Promise<JsonObject[]> {
    const body = await this.ticket('listTickets', 'list_tickets', true);
    return (body.tickets as JsonObject[] | undefined) ?? [];
  }

  /** A ticket with its messages. */
  get(ticketId: string): Promise<JsonObject> {
    return this.ticket('getTicket', 'get_ticket', true, { ticketId });
  }

  /** Open a ticket, optionally about one sandbox. */
  create(subject: string, body: string, options: { sandboxId?: string } = {}): Promise<JsonObject> {
    return this.ticket('createTicket', 'create_ticket', false, {
      subject,
      body,
      sandboxId: options.sandboxId ?? '',
    });
  }

  reply(ticketId: string, body: string): Promise<JsonObject> {
    return this.ticket('replyTicket', 'reply_ticket', false, { ticketId, body });
  }

  resolve(ticketId: string): Promise<JsonObject> {
    return this.ticket('resolveTicket', 'resolve_ticket', false, { ticketId });
  }

  /**
   * Add a file to a message you wrote (`create` and `reply` return its `messageId`). `file`
   * is a path or the bytes (then `fileName` is required); at most 10 MB and 5 files per
   * message.
   */
  async attach(
    ticketId: string,
    messageId: string,
    file: string | Uint8Array,
    options: { fileName?: string } = {}
  ): Promise<JsonObject> {
    const content = typeof file === 'string' ? await readFile(file) : file;
    const fileName = options.fileName ?? (typeof file === 'string' ? basename(file) : undefined);
    if (!fileName) throw new TypeError('fileName is required when passing bytes');
    return decode(
      (await this.client.control(
        'upload_attachment',
        o =>
          this.client.backend.support.uploadAttachment(
            create(UploadSupportAttachmentRequestSchema, {
              ticketId,
              messageId,
              fileName,
              content,
            }),
            o
          ),
        { idempotent: false }
      )) as never
    );
  }

  /** Fetch an attachment (its id is in `get`). */
  async download(attachmentId: string): Promise<SupportFile> {
    const resp = await this.client.control(
      'download_attachment',
      o =>
        this.client.backend.support.downloadAttachment(
          create(DownloadSupportAttachmentRequestSchema, { attachmentId }),
          o
        ),
      { idempotent: true }
    );
    return { fileName: resp.fileName, contentType: resp.contentType, content: resp.content };
  }
}
