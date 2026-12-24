/**
 * `sandbox.desktop`: screen, pointer, keyboard, clipboard, desktop sessions and Chrome.
 *
 * Actions run as an ordered batch (`act`) and always come back with a settled screenshot, so
 * an agent can look, act and look again in one call.
 */
import { create } from '@bufbuild/protobuf';
import {
  CloseBrowserRequestSchema,
  CloseDesktopSessionRequestSchema,
  DesktopActionSchema,
  GetBrowserStatusRequestSchema,
  GetClipboardRequestSchema,
  GetCursorPositionRequestSchema,
  GetDesktopCapabilitiesRequestSchema,
  GetDesktopSessionRequestSchema,
  ListDesktopSessionsRequestSchema,
  MouseButton,
  NavigateUrlRequestSchema,
  NewWindowRequestSchema,
  OpenDesktopSessionRequestSchema,
  PerformActionsRequestSchema,
  PrepareBrowserRequestSchema,
  ScreenshotRequestSchema,
  ScrollDirection,
  SetClipboardRequestSchema,
  type DesktopAction as ProtoAction,
  type DesktopSession as ProtoSession,
  type Screenshot as ProtoScreenshot,
} from './gen/zeish/desktop/v1/desktop_pb.js';
import type { DataAccess } from './data-access.js';
import type { CallOptions, DataPlane } from './transport.js';

type Button = 'left' | 'right' | 'middle' | 'back' | 'forward';
type Direction = 'up' | 'down' | 'left' | 'right';

/** One step of `act`. `modifiers` is a key list such as `"ctrl+shift"`. */
export type DesktopAction =
  | { type: 'move'; x: number; y: number }
  /** `count` 2 is a double click. */
  | { type: 'click'; x: number; y: number; button?: Button; count?: number; modifiers?: string }
  | { type: 'mouseDown'; button?: Button }
  | { type: 'mouseUp'; button?: Button }
  /** Press at the first point, move through the rest, release at the last. */
  | { type: 'drag'; path: [number, number][]; button?: Button; modifiers?: string }
  | {
      type: 'scroll';
      x: number;
      y: number;
      direction?: Direction;
      amount?: number;
      modifiers?: string;
    }
  | { type: 'text'; text: string }
  /** A key or chord such as `"Return"` or `"ctrl+c"`; `holdMs` holds it down. */
  | { type: 'key'; key: string; holdMs?: number }
  | { type: 'wait'; ms: number }
  /** An extra screenshot in the middle of a batch. */
  | { type: 'screenshot' }
  | { type: 'cursorPosition' };

/** A PNG of the display. */
export interface DesktopScreenshot {
  data: Uint8Array;
  width: number;
  height: number;
  display: string;
  capturedAtMs: number;
}

export interface ActionsResult {
  screenshot?: DesktopScreenshot;
  cursor?: [number, number];
  actionCount: number;
  durationMs: number;
  log: string;
  /** Set when an action failed; `failedIndex` says which one (later ones did not run). */
  error: string;
  failedIndex: number;
  ok: boolean;
}

export interface DesktopCapabilities {
  displayAvailable: boolean;
  screenshot: boolean;
  pointer: boolean;
  keyboard: boolean;
  drag: boolean;
  cursorPosition: boolean;
  clipboard: boolean;
  browser: boolean;
  vnc: boolean;
  missing: string[];
}

export interface DesktopSession {
  display: string;
  displayNumber: number;
  scope: string;
  ownerToken: string;
  viewportWidth: number;
  viewportHeight: number;
  cdpPort: number;
  vncPort: number;
  createdAtMs: number;
}

export interface BrowserStatus {
  running: boolean;
  cdpReady: boolean;
  cdpPort: number;
  cdpWsUrl: string;
  restartCount: number;
  chromeVersion: string;
}

const BUTTONS: Record<Button, MouseButton> = {
  left: MouseButton.LEFT,
  right: MouseButton.RIGHT,
  middle: MouseButton.MIDDLE,
  back: MouseButton.BACK,
  forward: MouseButton.FORWARD,
};
const DIRECTIONS: Record<Direction, ScrollDirection> = {
  up: ScrollDirection.UP,
  down: ScrollDirection.DOWN,
  left: ScrollDirection.LEFT,
  right: ScrollDirection.RIGHT,
};

function button(name: Button = 'left'): MouseButton {
  const value = BUTTONS[name];
  if (value === undefined) throw new TypeError(`button must be one of ${Object.keys(BUTTONS)}`);
  return value;
}

const point = (x: number, y: number) => ({ x, y });

function toProto(a: DesktopAction): ProtoAction {
  switch (a.type) {
    case 'move':
      return create(DesktopActionSchema, {
        action: { case: 'mouseMove', value: { coordinate: point(a.x, a.y) } as never },
      });
    case 'click':
      return create(DesktopActionSchema, {
        action: {
          case: 'click',
          value: {
            coordinate: point(a.x, a.y),
            button: button(a.button),
            count: a.count ?? 1,
            modifierKeys: a.modifiers ?? '',
          } as never,
        },
      });
    case 'mouseDown':
      return create(DesktopActionSchema, {
        action: { case: 'mouseDown', value: { button: button(a.button) } as never },
      });
    case 'mouseUp':
      return create(DesktopActionSchema, {
        action: { case: 'mouseUp', value: { button: button(a.button) } as never },
      });
    case 'drag':
      return create(DesktopActionSchema, {
        action: {
          case: 'drag',
          value: {
            path: a.path.map(([x, y]) => point(x, y)),
            button: button(a.button),
            modifierKeys: a.modifiers ?? '',
          } as never,
        },
      });
    case 'scroll': {
      const direction = DIRECTIONS[a.direction ?? 'down'];
      if (direction === undefined)
        throw new TypeError(`direction must be one of ${Object.keys(DIRECTIONS)}`);
      return create(DesktopActionSchema, {
        action: {
          case: 'scroll',
          value: {
            coordinate: point(a.x, a.y),
            direction,
            amount: a.amount ?? 3,
            modifierKeys: a.modifiers ?? '',
          } as never,
        },
      });
    }
    case 'text':
      return create(DesktopActionSchema, {
        action: { case: 'type', value: { text: a.text } as never },
      });
    case 'key':
      return create(DesktopActionSchema, {
        action: { case: 'key', value: { key: a.key, holdDurationMs: a.holdMs ?? 0 } as never },
      });
    case 'wait':
      return create(DesktopActionSchema, {
        action: { case: 'wait', value: { durationMs: a.ms } as never },
      });
    case 'screenshot':
      return create(DesktopActionSchema, { action: { case: 'screenshot', value: {} as never } });
    case 'cursorPosition':
      return create(DesktopActionSchema, {
        action: { case: 'cursorPosition', value: {} as never },
      });
  }
}

const screenshotOf = (m: ProtoScreenshot): DesktopScreenshot => ({
  data: m.data,
  width: m.width,
  height: m.height,
  display: m.display,
  capturedAtMs: Number(m.capturedAtUnixMs),
});

const sessionOf = (m: ProtoSession | undefined): DesktopSession => ({
  display: m?.display ?? '',
  displayNumber: m?.displayNumber ?? 0,
  scope: m?.scope ?? '',
  ownerToken: m?.ownerToken ?? '',
  viewportWidth: m?.viewportWidth ?? 0,
  viewportHeight: m?.viewportHeight ?? 0,
  cdpPort: m?.cdpPort ?? 0,
  vncPort: m?.vncPort ?? 0,
  createdAtMs: Number(m?.createdAtUnixMs ?? 0),
});

/** `sandbox.desktop`. `display` is `"d1"` (the primary desktop) unless a session says otherwise. */
export class Desktop {
  constructor(
    private readonly access: DataAccess,
    private readonly ownerToken = ''
  ) {}

  /** The same desktop, with every call carrying the owner token of a fork display. */
  withOwner(ownerToken: string): Desktop {
    return new Desktop(this.access, ownerToken);
  }

  private call<T>(
    label: string,
    fn: (plane: DataPlane, o: CallOptions) => Promise<T>,
    options: { idempotent: boolean }
  ): Promise<T> {
    return this.access.unary(label, fn, {
      idempotent: options.idempotent,
      desktop: true,
      headers: this.ownerToken ? { 'x-zeish-window-owner': this.ownerToken } : undefined,
    });
  }

  async capabilities(display = 'd1'): Promise<DesktopCapabilities> {
    const r = await this.call(
      'desktop.get_desktop_capabilities',
      (plane, o) =>
        plane.desktop.getDesktopCapabilities(
          create(GetDesktopCapabilitiesRequestSchema, { display }),
          o
        ),
      { idempotent: true }
    );
    return {
      displayAvailable: r.displayAvailable,
      screenshot: r.screenshot,
      pointer: r.pointer,
      keyboard: r.keyboard,
      drag: r.drag,
      cursorPosition: r.cursorPosition,
      clipboard: r.clipboard,
      browser: r.browser,
      vnc: r.vnc,
      missing: [...r.missing],
    };
  }

  /**
   * Run actions in order, then return a settled screenshot and the cursor position. Never
   * retried: a repeated click is not safe. A failed action is reported in the result (`ok` is
   * false), not thrown.
   */
  async act(
    actions: DesktopAction[],
    options: { display?: string; description?: string; bindUnmappedCharacters?: boolean } = {}
  ): Promise<ActionsResult> {
    const req = create(PerformActionsRequestSchema, {
      display: options.display ?? 'd1',
      actions: actions.map(toProto),
      description: options.description ?? '',
      bindUnmappedCharacters: options.bindUnmappedCharacters ?? false,
    });
    const r = await this.call(
      'desktop.perform_actions',
      (plane, o) => plane.desktop.performActions(req, o),
      { idempotent: false }
    );
    return {
      screenshot: r.screenshot ? screenshotOf(r.screenshot) : undefined,
      cursor: r.cursorPosition ? [r.cursorPosition.x, r.cursorPosition.y] : undefined,
      actionCount: r.actionCount,
      durationMs: Number(r.durationMs),
      log: r.log,
      error: r.error,
      failedIndex: r.failedActionIndex,
      ok: !r.error,
    };
  }

  async screenshot(display = 'd1'): Promise<DesktopScreenshot> {
    const r = await this.call(
      'desktop.screenshot',
      (plane, o) => plane.desktop.screenshot(create(ScreenshotRequestSchema, { display }), o),
      { idempotent: true }
    );
    return screenshotOf(r.screenshot!);
  }

  async cursorPosition(display = 'd1'): Promise<[number, number]> {
    const r = await this.call(
      'desktop.get_cursor_position',
      (plane, o) =>
        plane.desktop.getCursorPosition(create(GetCursorPositionRequestSchema, { display }), o),
      { idempotent: true }
    );
    return [r.cursorPosition?.x ?? 0, r.cursorPosition?.y ?? 0];
  }

  async getClipboard(display = 'd1'): Promise<string> {
    const r = await this.call(
      'desktop.get_clipboard',
      (plane, o) => plane.desktop.getClipboard(create(GetClipboardRequestSchema, { display }), o),
      { idempotent: true }
    );
    return r.text;
  }

  async setClipboard(text: string, display = 'd1'): Promise<void> {
    await this.call(
      'desktop.set_clipboard',
      (plane, o) =>
        plane.desktop.setClipboard(create(SetClipboardRequestSchema, { display, text }), o),
      { idempotent: true }
    );
  }

  /** Open an extra desktop (`d2`...) with its own windows and browser. */
  async openSession(
    options: { scope?: string; ownerToken?: string; viewport?: [number, number] } = {}
  ): Promise<DesktopSession> {
    const [viewportWidth, viewportHeight] = options.viewport ?? [0, 0];
    const r = await this.call(
      'desktop.open_desktop_session',
      (plane, o) =>
        plane.desktop.openDesktopSession(
          create(OpenDesktopSessionRequestSchema, {
            scope: options.scope ?? '',
            ownerToken: options.ownerToken ?? '',
            viewportWidth,
            viewportHeight,
          }),
          o
        ),
      { idempotent: false }
    );
    return sessionOf(r.session);
  }

  async getSession(display: string): Promise<DesktopSession> {
    const r = await this.call(
      'desktop.get_desktop_session',
      (plane, o) =>
        plane.desktop.getDesktopSession(create(GetDesktopSessionRequestSchema, { display }), o),
      { idempotent: true }
    );
    return sessionOf(r.session);
  }

  async sessions(): Promise<DesktopSession[]> {
    const r = await this.call(
      'desktop.list_desktop_sessions',
      (plane, o) => plane.desktop.listDesktopSessions(create(ListDesktopSessionsRequestSchema), o),
      { idempotent: true }
    );
    return r.sessions.map(sessionOf);
  }

  async closeSession(display: string, options: { ownerToken?: string } = {}): Promise<void> {
    await this.call(
      'desktop.close_desktop_session',
      (plane, o) =>
        plane.desktop.closeDesktopSession(
          create(CloseDesktopSessionRequestSchema, {
            display,
            ownerToken: options.ownerToken ?? '',
          }),
          o
        ),
      { idempotent: true }
    );
  }

  /** Start Chrome on the display and wait until its DevTools endpoint answers. */
  async prepareBrowser(display = 'd1'): Promise<BrowserStatus> {
    const r = await this.call(
      'desktop.prepare_browser',
      (plane, o) =>
        plane.desktop.prepareBrowser(create(PrepareBrowserRequestSchema, { display }), o),
      { idempotent: false }
    );
    return {
      running: true,
      cdpReady: r.cdpReady,
      cdpPort: r.cdpPort,
      cdpWsUrl: r.cdpWsUrl,
      restartCount: 0,
      chromeVersion: r.chromeVersion,
    };
  }

  async newWindow(url = '', display = 'd1'): Promise<BrowserStatus> {
    const r = await this.call(
      'desktop.new_window',
      (plane, o) => plane.desktop.newWindow(create(NewWindowRequestSchema, { display, url }), o),
      { idempotent: false }
    );
    return {
      running: true,
      cdpReady: true,
      cdpPort: r.cdpPort,
      cdpWsUrl: r.cdpWsUrl,
      restartCount: 0,
      chromeVersion: '',
    };
  }

  /** Open `url` in the browser; returns the DevTools target id. */
  async navigate(url: string, display = 'd1'): Promise<string> {
    const r = await this.call(
      'desktop.navigate_url',
      (plane, o) =>
        plane.desktop.navigateUrl(create(NavigateUrlRequestSchema, { display, url }), o),
      { idempotent: false }
    );
    return r.targetId;
  }

  async browserStatus(display = 'd1'): Promise<BrowserStatus> {
    const r = await this.call(
      'desktop.get_browser_status',
      (plane, o) =>
        plane.desktop.getBrowserStatus(create(GetBrowserStatusRequestSchema, { display }), o),
      { idempotent: true }
    );
    return {
      running: r.running,
      cdpReady: r.cdpReady,
      cdpPort: r.cdpPort,
      cdpWsUrl: r.cdpWsUrl,
      restartCount: r.restartCount,
      chromeVersion: '',
    };
  }

  async closeBrowser(display = 'd1'): Promise<void> {
    await this.call(
      'desktop.close_browser',
      (plane, o) => plane.desktop.closeBrowser(create(CloseBrowserRequestSchema, { display }), o),
      { idempotent: true }
    );
  }
}
