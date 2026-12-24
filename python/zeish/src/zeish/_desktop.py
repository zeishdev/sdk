"""``sandbox.desktop``: screen, pointer, keyboard, clipboard, desktop sessions and Chrome.

Actions run as an ordered batch (``act``) and always come back with a settled screenshot, so
an agent can look, act and look again in one call. Build actions with ``Click``, ``TypeText`` and
the other action classes below.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from zeish.desktop.v1 import desktop_pb2 as pb

if TYPE_CHECKING:
    from zeish._sandbox import _DataAccess

_BUTTONS = {
    "left": pb.MOUSE_BUTTON_LEFT,
    "right": pb.MOUSE_BUTTON_RIGHT,
    "middle": pb.MOUSE_BUTTON_MIDDLE,
    "back": pb.MOUSE_BUTTON_BACK,
    "forward": pb.MOUSE_BUTTON_FORWARD,
}
_DIRECTIONS = {
    "up": pb.SCROLL_DIRECTION_UP,
    "down": pb.SCROLL_DIRECTION_DOWN,
    "left": pb.SCROLL_DIRECTION_LEFT,
    "right": pb.SCROLL_DIRECTION_RIGHT,
}


def _button(name: str) -> int:
    try:
        return _BUTTONS[name]
    except KeyError:
        raise ValueError(f"button must be one of {sorted(_BUTTONS)}, not {name!r}") from None


def _point(x: int, y: int) -> pb.Coordinate:
    return pb.Coordinate(x=x, y=y)


@dataclass(frozen=True)
class MouseMove:
    x: int
    y: int

    def _proto(self) -> pb.DesktopAction:
        return pb.DesktopAction(mouse_move=pb.MouseMoveAction(coordinate=_point(self.x, self.y)))


@dataclass(frozen=True)
class Click:
    """``count`` 2 is a double click. ``modifiers`` is a key list such as ``"ctrl+shift"``."""

    x: int
    y: int
    button: str = "left"
    count: int = 1
    modifiers: str = ""

    def _proto(self) -> pb.DesktopAction:
        return pb.DesktopAction(
            click=pb.ClickAction(
                coordinate=_point(self.x, self.y),
                button=_button(self.button),
                count=self.count,
                modifier_keys=self.modifiers,
            )
        )


@dataclass(frozen=True)
class MouseDown:
    button: str = "left"

    def _proto(self) -> pb.DesktopAction:
        return pb.DesktopAction(mouse_down=pb.MouseDownAction(button=_button(self.button)))


@dataclass(frozen=True)
class MouseUp:
    button: str = "left"

    def _proto(self) -> pb.DesktopAction:
        return pb.DesktopAction(mouse_up=pb.MouseUpAction(button=_button(self.button)))


@dataclass(frozen=True)
class Drag:
    """Press at the first point, move through the rest, release at the last."""

    path: list[tuple[int, int]]
    button: str = "left"
    modifiers: str = ""

    def _proto(self) -> pb.DesktopAction:
        return pb.DesktopAction(
            drag=pb.DragAction(
                path=[_point(x, y) for x, y in self.path],
                button=_button(self.button),
                modifier_keys=self.modifiers,
            )
        )


@dataclass(frozen=True)
class Scroll:
    x: int
    y: int
    direction: str = "down"
    amount: int = 3
    modifiers: str = ""

    def _proto(self) -> pb.DesktopAction:
        if self.direction not in _DIRECTIONS:
            raise ValueError(f"direction must be one of {sorted(_DIRECTIONS)}")
        return pb.DesktopAction(
            scroll=pb.ScrollAction(
                coordinate=_point(self.x, self.y),
                direction=_DIRECTIONS[self.direction],
                amount=self.amount,
                modifier_keys=self.modifiers,
            )
        )


@dataclass(frozen=True)
class TypeText:
    text: str

    def _proto(self) -> pb.DesktopAction:
        return pb.DesktopAction(type=pb.TypeAction(text=self.text))


@dataclass(frozen=True)
class PressKey:
    """A key or chord such as ``"Return"`` or ``"ctrl+c"``; ``hold_ms`` holds it down."""

    key: str
    hold_ms: int = 0

    def _proto(self) -> pb.DesktopAction:
        return pb.DesktopAction(key=pb.KeyAction(key=self.key, hold_duration_ms=self.hold_ms))


@dataclass(frozen=True)
class Wait:
    ms: int

    def _proto(self) -> pb.DesktopAction:
        return pb.DesktopAction(wait=pb.WaitAction(duration_ms=self.ms))


@dataclass(frozen=True)
class TakeScreenshot:
    """An extra screenshot in the middle of a batch."""

    def _proto(self) -> pb.DesktopAction:
        return pb.DesktopAction(screenshot=pb.ScreenshotAction())


@dataclass(frozen=True)
class CursorPosition:
    def _proto(self) -> pb.DesktopAction:
        return pb.DesktopAction(cursor_position=pb.CursorPositionAction())


Action = (
    MouseMove
    | Click
    | MouseDown
    | MouseUp
    | Drag
    | Scroll
    | TypeText
    | PressKey
    | Wait
    | TakeScreenshot
    | CursorPosition
)


@dataclass(frozen=True)
class DesktopScreenshot:
    """A PNG of the display."""

    data: bytes
    width: int
    height: int
    display: str
    captured_at_ms: int


@dataclass(frozen=True)
class ActionsResult:
    screenshot: DesktopScreenshot | None
    cursor: tuple[int, int] | None
    action_count: int
    duration_ms: int
    log: str = ""
    # Set when an action failed; ``failed_index`` says which one (later ones did not run).
    error: str = ""
    failed_index: int = 0

    @property
    def ok(self) -> bool:
        return not self.error


@dataclass(frozen=True)
class DesktopCapabilities:
    display_available: bool
    screenshot: bool
    pointer: bool
    keyboard: bool
    drag: bool
    cursor_position: bool
    clipboard: bool
    browser: bool
    vnc: bool
    missing: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class DesktopSession:
    display: str
    display_number: int
    scope: str
    owner_token: str
    viewport_width: int
    viewport_height: int
    cdp_port: int
    vnc_port: int
    created_at_ms: int


@dataclass(frozen=True)
class BrowserStatus:
    running: bool
    cdp_ready: bool
    cdp_port: int
    cdp_ws_url: str
    restart_count: int = 0
    chrome_version: str = ""


def _screenshot(m: pb.Screenshot) -> DesktopScreenshot:
    return DesktopScreenshot(bytes(m.data), m.width, m.height, m.display, m.captured_at_unix_ms)


def _session(m: pb.DesktopSession) -> DesktopSession:
    return DesktopSession(
        m.display,
        m.display_number,
        m.scope,
        m.owner_token,
        m.viewport_width,
        m.viewport_height,
        m.cdp_port,
        m.vnc_port,
        m.created_at_unix_ms,
    )


class AsyncDesktop:
    """``sandbox.desktop``. ``display`` is ``"d1"`` (the primary desktop) unless a session from
    ``open_session`` says otherwise."""

    def __init__(self, access: _DataAccess) -> None:
        self._access = access

    async def _call(
        self, method: str, request: object, idempotent: bool = True, owner_token: str = ""
    ):
        # An owned (fork) display also needs the owner token, or the call is denied.
        extra = {"x-zeish-window-owner": owner_token} if owner_token else None
        return await self._access.unary(
            "desktop", method, request, idempotent=idempotent, extra_headers=extra
        )

    async def capabilities(
        self, display: str = "d1", *, owner_token: str = ""
    ) -> DesktopCapabilities:
        r = await self._call(
            "get_desktop_capabilities",
            pb.GetDesktopCapabilitiesRequest(display=display),
            owner_token=owner_token,
        )
        return DesktopCapabilities(
            r.display_available,
            r.screenshot,
            r.pointer,
            r.keyboard,
            r.drag,
            r.cursor_position,
            r.clipboard,
            r.browser,
            r.vnc,
            list(r.missing),
        )

    async def act(
        self,
        actions: list[Action],
        *,
        display: str = "d1",
        description: str = "",
        bind_unmapped_characters: bool = False,
        owner_token: str = "",
    ) -> ActionsResult:
        """Run actions in order, then return a settled screenshot and the cursor position.
        Never retried: a repeated click is not safe. A failed action is reported in the result
        (``ok`` is false), not raised."""
        r = await self._call(
            "perform_actions",
            pb.PerformActionsRequest(
                display=display,
                actions=[a._proto() for a in actions],
                description=description,
                bind_unmapped_characters=bind_unmapped_characters,
            ),
            idempotent=False,
            owner_token=owner_token,
        )
        return ActionsResult(
            _screenshot(r.screenshot) if r.HasField("screenshot") else None,
            (r.cursor_position.x, r.cursor_position.y) if r.HasField("cursor_position") else None,
            r.action_count,
            r.duration_ms,
            r.log,
            r.error,
            r.failed_action_index,
        )

    async def screenshot(self, display: str = "d1", *, owner_token: str = "") -> DesktopScreenshot:
        r = await self._call(
            "screenshot", pb.ScreenshotRequest(display=display), owner_token=owner_token
        )
        return _screenshot(r.screenshot)

    async def cursor_position(
        self, display: str = "d1", *, owner_token: str = ""
    ) -> tuple[int, int]:
        r = await self._call(
            "get_cursor_position",
            pb.GetCursorPositionRequest(display=display),
            owner_token=owner_token,
        )
        return (r.cursor_position.x, r.cursor_position.y)

    async def get_clipboard(self, display: str = "d1", *, owner_token: str = "") -> str:
        r = await self._call(
            "get_clipboard", pb.GetClipboardRequest(display=display), owner_token=owner_token
        )
        return r.text

    async def set_clipboard(self, text: str, display: str = "d1", *, owner_token: str = "") -> None:
        await self._call(
            "set_clipboard",
            pb.SetClipboardRequest(display=display, text=text),
            idempotent=True,
            owner_token=owner_token,
        )

    async def open_session(
        self,
        *,
        scope: str = "",
        owner_token: str = "",
        viewport: tuple[int, int] | None = None,
    ) -> DesktopSession:
        """Open an extra desktop (``d2``...) with its own windows and browser."""
        w, h = viewport or (0, 0)
        r = await self._call(
            "open_desktop_session",
            pb.OpenDesktopSessionRequest(
                scope=scope, owner_token=owner_token, viewport_width=w, viewport_height=h
            ),
            idempotent=False,
        )
        return _session(r.session)

    async def get_session(self, display: str, *, owner_token: str = "") -> DesktopSession:
        r = await self._call(
            "get_desktop_session",
            pb.GetDesktopSessionRequest(display=display),
            owner_token=owner_token,
        )
        return _session(r.session)

    async def sessions(self) -> list[DesktopSession]:
        r = await self._call("list_desktop_sessions", pb.ListDesktopSessionsRequest())
        return [_session(s) for s in r.sessions]

    async def close_session(self, display: str, *, owner_token: str = "") -> None:
        await self._call(
            "close_desktop_session",
            pb.CloseDesktopSessionRequest(display=display, owner_token=owner_token),
            idempotent=True,
        )

    async def prepare_browser(self, display: str = "d1", *, owner_token: str = "") -> BrowserStatus:
        """Start Chrome on the display and wait until its DevTools endpoint answers."""
        r = await self._call(
            "prepare_browser",
            pb.PrepareBrowserRequest(display=display),
            idempotent=False,
            owner_token=owner_token,
        )
        return BrowserStatus(
            True, r.cdp_ready, r.cdp_port, r.cdp_ws_url, chrome_version=r.chrome_version
        )

    async def new_window(
        self, url: str = "", display: str = "d1", *, owner_token: str = ""
    ) -> BrowserStatus:
        r = await self._call(
            "new_window",
            pb.NewWindowRequest(display=display, url=url),
            idempotent=False,
            owner_token=owner_token,
        )
        return BrowserStatus(True, True, r.cdp_port, r.cdp_ws_url)

    async def navigate(self, url: str, display: str = "d1", *, owner_token: str = "") -> str:
        """Open ``url`` in the browser; returns the DevTools target id."""
        r = await self._call(
            "navigate_url",
            pb.NavigateUrlRequest(display=display, url=url),
            idempotent=False,
            owner_token=owner_token,
        )
        return r.target_id

    async def browser_status(self, display: str = "d1", *, owner_token: str = "") -> BrowserStatus:
        r = await self._call(
            "get_browser_status",
            pb.GetBrowserStatusRequest(display=display),
            owner_token=owner_token,
        )
        return BrowserStatus(r.running, r.cdp_ready, r.cdp_port, r.cdp_ws_url, r.restart_count)

    async def close_browser(self, display: str = "d1", *, owner_token: str = "") -> None:
        await self._call(
            "close_browser",
            pb.CloseBrowserRequest(display=display),
            idempotent=True,
            owner_token=owner_token,
        )
