from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class MouseButton(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    MOUSE_BUTTON_UNSPECIFIED: _ClassVar[MouseButton]
    MOUSE_BUTTON_LEFT: _ClassVar[MouseButton]
    MOUSE_BUTTON_RIGHT: _ClassVar[MouseButton]
    MOUSE_BUTTON_MIDDLE: _ClassVar[MouseButton]
    MOUSE_BUTTON_BACK: _ClassVar[MouseButton]
    MOUSE_BUTTON_FORWARD: _ClassVar[MouseButton]

class ScrollDirection(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SCROLL_DIRECTION_UNSPECIFIED: _ClassVar[ScrollDirection]
    SCROLL_DIRECTION_UP: _ClassVar[ScrollDirection]
    SCROLL_DIRECTION_DOWN: _ClassVar[ScrollDirection]
    SCROLL_DIRECTION_LEFT: _ClassVar[ScrollDirection]
    SCROLL_DIRECTION_RIGHT: _ClassVar[ScrollDirection]
MOUSE_BUTTON_UNSPECIFIED: MouseButton
MOUSE_BUTTON_LEFT: MouseButton
MOUSE_BUTTON_RIGHT: MouseButton
MOUSE_BUTTON_MIDDLE: MouseButton
MOUSE_BUTTON_BACK: MouseButton
MOUSE_BUTTON_FORWARD: MouseButton
SCROLL_DIRECTION_UNSPECIFIED: ScrollDirection
SCROLL_DIRECTION_UP: ScrollDirection
SCROLL_DIRECTION_DOWN: ScrollDirection
SCROLL_DIRECTION_LEFT: ScrollDirection
SCROLL_DIRECTION_RIGHT: ScrollDirection

class DesktopSession(_message.Message):
    __slots__ = ("display", "display_number", "scope", "owner_token", "viewport_width", "viewport_height", "cdp_port", "vnc_port", "created_at_unix_ms")
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_NUMBER_FIELD_NUMBER: _ClassVar[int]
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    OWNER_TOKEN_FIELD_NUMBER: _ClassVar[int]
    VIEWPORT_WIDTH_FIELD_NUMBER: _ClassVar[int]
    VIEWPORT_HEIGHT_FIELD_NUMBER: _ClassVar[int]
    CDP_PORT_FIELD_NUMBER: _ClassVar[int]
    VNC_PORT_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_UNIX_MS_FIELD_NUMBER: _ClassVar[int]
    display: str
    display_number: int
    scope: str
    owner_token: str
    viewport_width: int
    viewport_height: int
    cdp_port: int
    vnc_port: int
    created_at_unix_ms: int
    def __init__(self, display: _Optional[str] = ..., display_number: _Optional[int] = ..., scope: _Optional[str] = ..., owner_token: _Optional[str] = ..., viewport_width: _Optional[int] = ..., viewport_height: _Optional[int] = ..., cdp_port: _Optional[int] = ..., vnc_port: _Optional[int] = ..., created_at_unix_ms: _Optional[int] = ...) -> None: ...

class OpenDesktopSessionRequest(_message.Message):
    __slots__ = ("scope", "owner_token", "viewport_width", "viewport_height")
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    OWNER_TOKEN_FIELD_NUMBER: _ClassVar[int]
    VIEWPORT_WIDTH_FIELD_NUMBER: _ClassVar[int]
    VIEWPORT_HEIGHT_FIELD_NUMBER: _ClassVar[int]
    scope: str
    owner_token: str
    viewport_width: int
    viewport_height: int
    def __init__(self, scope: _Optional[str] = ..., owner_token: _Optional[str] = ..., viewport_width: _Optional[int] = ..., viewport_height: _Optional[int] = ...) -> None: ...

class OpenDesktopSessionResponse(_message.Message):
    __slots__ = ("session",)
    SESSION_FIELD_NUMBER: _ClassVar[int]
    session: DesktopSession
    def __init__(self, session: _Optional[_Union[DesktopSession, _Mapping]] = ...) -> None: ...

class GetDesktopSessionRequest(_message.Message):
    __slots__ = ("display",)
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    display: str
    def __init__(self, display: _Optional[str] = ...) -> None: ...

class GetDesktopSessionResponse(_message.Message):
    __slots__ = ("session",)
    SESSION_FIELD_NUMBER: _ClassVar[int]
    session: DesktopSession
    def __init__(self, session: _Optional[_Union[DesktopSession, _Mapping]] = ...) -> None: ...

class ListDesktopSessionsRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class ListDesktopSessionsResponse(_message.Message):
    __slots__ = ("sessions",)
    SESSIONS_FIELD_NUMBER: _ClassVar[int]
    sessions: _containers.RepeatedCompositeFieldContainer[DesktopSession]
    def __init__(self, sessions: _Optional[_Iterable[_Union[DesktopSession, _Mapping]]] = ...) -> None: ...

class CloseDesktopSessionRequest(_message.Message):
    __slots__ = ("display", "owner_token")
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    OWNER_TOKEN_FIELD_NUMBER: _ClassVar[int]
    display: str
    owner_token: str
    def __init__(self, display: _Optional[str] = ..., owner_token: _Optional[str] = ...) -> None: ...

class CloseDesktopSessionResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class PrepareBrowserRequest(_message.Message):
    __slots__ = ("display",)
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    display: str
    def __init__(self, display: _Optional[str] = ...) -> None: ...

class PrepareBrowserResponse(_message.Message):
    __slots__ = ("cdp_ready", "cdp_port", "cdp_ws_url", "chrome_version")
    CDP_READY_FIELD_NUMBER: _ClassVar[int]
    CDP_PORT_FIELD_NUMBER: _ClassVar[int]
    CDP_WS_URL_FIELD_NUMBER: _ClassVar[int]
    CHROME_VERSION_FIELD_NUMBER: _ClassVar[int]
    cdp_ready: bool
    cdp_port: int
    cdp_ws_url: str
    chrome_version: str
    def __init__(self, cdp_ready: _Optional[bool] = ..., cdp_port: _Optional[int] = ..., cdp_ws_url: _Optional[str] = ..., chrome_version: _Optional[str] = ...) -> None: ...

class NewWindowRequest(_message.Message):
    __slots__ = ("display", "url")
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    URL_FIELD_NUMBER: _ClassVar[int]
    display: str
    url: str
    def __init__(self, display: _Optional[str] = ..., url: _Optional[str] = ...) -> None: ...

class NewWindowResponse(_message.Message):
    __slots__ = ("cdp_port", "cdp_ws_url")
    CDP_PORT_FIELD_NUMBER: _ClassVar[int]
    CDP_WS_URL_FIELD_NUMBER: _ClassVar[int]
    cdp_port: int
    cdp_ws_url: str
    def __init__(self, cdp_port: _Optional[int] = ..., cdp_ws_url: _Optional[str] = ...) -> None: ...

class NavigateUrlRequest(_message.Message):
    __slots__ = ("display", "url")
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    URL_FIELD_NUMBER: _ClassVar[int]
    display: str
    url: str
    def __init__(self, display: _Optional[str] = ..., url: _Optional[str] = ...) -> None: ...

class NavigateUrlResponse(_message.Message):
    __slots__ = ("target_id",)
    TARGET_ID_FIELD_NUMBER: _ClassVar[int]
    target_id: str
    def __init__(self, target_id: _Optional[str] = ...) -> None: ...

class GetBrowserStatusRequest(_message.Message):
    __slots__ = ("display",)
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    display: str
    def __init__(self, display: _Optional[str] = ...) -> None: ...

class GetBrowserStatusResponse(_message.Message):
    __slots__ = ("running", "cdp_ready", "cdp_port", "cdp_ws_url", "restart_count")
    RUNNING_FIELD_NUMBER: _ClassVar[int]
    CDP_READY_FIELD_NUMBER: _ClassVar[int]
    CDP_PORT_FIELD_NUMBER: _ClassVar[int]
    CDP_WS_URL_FIELD_NUMBER: _ClassVar[int]
    RESTART_COUNT_FIELD_NUMBER: _ClassVar[int]
    running: bool
    cdp_ready: bool
    cdp_port: int
    cdp_ws_url: str
    restart_count: int
    def __init__(self, running: _Optional[bool] = ..., cdp_ready: _Optional[bool] = ..., cdp_port: _Optional[int] = ..., cdp_ws_url: _Optional[str] = ..., restart_count: _Optional[int] = ...) -> None: ...

class CloseBrowserRequest(_message.Message):
    __slots__ = ("display",)
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    display: str
    def __init__(self, display: _Optional[str] = ...) -> None: ...

class CloseBrowserResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class Coordinate(_message.Message):
    __slots__ = ("x", "y")
    X_FIELD_NUMBER: _ClassVar[int]
    Y_FIELD_NUMBER: _ClassVar[int]
    x: int
    y: int
    def __init__(self, x: _Optional[int] = ..., y: _Optional[int] = ...) -> None: ...

class MouseMoveAction(_message.Message):
    __slots__ = ("coordinate",)
    COORDINATE_FIELD_NUMBER: _ClassVar[int]
    coordinate: Coordinate
    def __init__(self, coordinate: _Optional[_Union[Coordinate, _Mapping]] = ...) -> None: ...

class ClickAction(_message.Message):
    __slots__ = ("coordinate", "button", "count", "modifier_keys")
    COORDINATE_FIELD_NUMBER: _ClassVar[int]
    BUTTON_FIELD_NUMBER: _ClassVar[int]
    COUNT_FIELD_NUMBER: _ClassVar[int]
    MODIFIER_KEYS_FIELD_NUMBER: _ClassVar[int]
    coordinate: Coordinate
    button: MouseButton
    count: int
    modifier_keys: str
    def __init__(self, coordinate: _Optional[_Union[Coordinate, _Mapping]] = ..., button: _Optional[_Union[MouseButton, str]] = ..., count: _Optional[int] = ..., modifier_keys: _Optional[str] = ...) -> None: ...

class MouseDownAction(_message.Message):
    __slots__ = ("button",)
    BUTTON_FIELD_NUMBER: _ClassVar[int]
    button: MouseButton
    def __init__(self, button: _Optional[_Union[MouseButton, str]] = ...) -> None: ...

class MouseUpAction(_message.Message):
    __slots__ = ("button",)
    BUTTON_FIELD_NUMBER: _ClassVar[int]
    button: MouseButton
    def __init__(self, button: _Optional[_Union[MouseButton, str]] = ...) -> None: ...

class DragAction(_message.Message):
    __slots__ = ("path", "button", "modifier_keys")
    PATH_FIELD_NUMBER: _ClassVar[int]
    BUTTON_FIELD_NUMBER: _ClassVar[int]
    MODIFIER_KEYS_FIELD_NUMBER: _ClassVar[int]
    path: _containers.RepeatedCompositeFieldContainer[Coordinate]
    button: MouseButton
    modifier_keys: str
    def __init__(self, path: _Optional[_Iterable[_Union[Coordinate, _Mapping]]] = ..., button: _Optional[_Union[MouseButton, str]] = ..., modifier_keys: _Optional[str] = ...) -> None: ...

class ScrollAction(_message.Message):
    __slots__ = ("coordinate", "direction", "amount", "modifier_keys")
    COORDINATE_FIELD_NUMBER: _ClassVar[int]
    DIRECTION_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_FIELD_NUMBER: _ClassVar[int]
    MODIFIER_KEYS_FIELD_NUMBER: _ClassVar[int]
    coordinate: Coordinate
    direction: ScrollDirection
    amount: int
    modifier_keys: str
    def __init__(self, coordinate: _Optional[_Union[Coordinate, _Mapping]] = ..., direction: _Optional[_Union[ScrollDirection, str]] = ..., amount: _Optional[int] = ..., modifier_keys: _Optional[str] = ...) -> None: ...

class TypeAction(_message.Message):
    __slots__ = ("text",)
    TEXT_FIELD_NUMBER: _ClassVar[int]
    text: str
    def __init__(self, text: _Optional[str] = ...) -> None: ...

class KeyAction(_message.Message):
    __slots__ = ("key", "hold_duration_ms")
    KEY_FIELD_NUMBER: _ClassVar[int]
    HOLD_DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    key: str
    hold_duration_ms: int
    def __init__(self, key: _Optional[str] = ..., hold_duration_ms: _Optional[int] = ...) -> None: ...

class WaitAction(_message.Message):
    __slots__ = ("duration_ms",)
    DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    duration_ms: int
    def __init__(self, duration_ms: _Optional[int] = ...) -> None: ...

class ScreenshotAction(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class CursorPositionAction(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class DesktopAction(_message.Message):
    __slots__ = ("mouse_move", "click", "mouse_down", "mouse_up", "drag", "scroll", "type", "key", "wait", "screenshot", "cursor_position")
    MOUSE_MOVE_FIELD_NUMBER: _ClassVar[int]
    CLICK_FIELD_NUMBER: _ClassVar[int]
    MOUSE_DOWN_FIELD_NUMBER: _ClassVar[int]
    MOUSE_UP_FIELD_NUMBER: _ClassVar[int]
    DRAG_FIELD_NUMBER: _ClassVar[int]
    SCROLL_FIELD_NUMBER: _ClassVar[int]
    TYPE_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    WAIT_FIELD_NUMBER: _ClassVar[int]
    SCREENSHOT_FIELD_NUMBER: _ClassVar[int]
    CURSOR_POSITION_FIELD_NUMBER: _ClassVar[int]
    mouse_move: MouseMoveAction
    click: ClickAction
    mouse_down: MouseDownAction
    mouse_up: MouseUpAction
    drag: DragAction
    scroll: ScrollAction
    type: TypeAction
    key: KeyAction
    wait: WaitAction
    screenshot: ScreenshotAction
    cursor_position: CursorPositionAction
    def __init__(self, mouse_move: _Optional[_Union[MouseMoveAction, _Mapping]] = ..., click: _Optional[_Union[ClickAction, _Mapping]] = ..., mouse_down: _Optional[_Union[MouseDownAction, _Mapping]] = ..., mouse_up: _Optional[_Union[MouseUpAction, _Mapping]] = ..., drag: _Optional[_Union[DragAction, _Mapping]] = ..., scroll: _Optional[_Union[ScrollAction, _Mapping]] = ..., type: _Optional[_Union[TypeAction, _Mapping]] = ..., key: _Optional[_Union[KeyAction, _Mapping]] = ..., wait: _Optional[_Union[WaitAction, _Mapping]] = ..., screenshot: _Optional[_Union[ScreenshotAction, _Mapping]] = ..., cursor_position: _Optional[_Union[CursorPositionAction, _Mapping]] = ...) -> None: ...

class Screenshot(_message.Message):
    __slots__ = ("data", "width", "height", "display", "captured_at_unix_ms")
    DATA_FIELD_NUMBER: _ClassVar[int]
    WIDTH_FIELD_NUMBER: _ClassVar[int]
    HEIGHT_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    CAPTURED_AT_UNIX_MS_FIELD_NUMBER: _ClassVar[int]
    data: bytes
    width: int
    height: int
    display: str
    captured_at_unix_ms: int
    def __init__(self, data: _Optional[bytes] = ..., width: _Optional[int] = ..., height: _Optional[int] = ..., display: _Optional[str] = ..., captured_at_unix_ms: _Optional[int] = ...) -> None: ...

class PerformActionsRequest(_message.Message):
    __slots__ = ("tool_call_id", "display", "actions", "description", "bind_unmapped_characters")
    TOOL_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    ACTIONS_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    BIND_UNMAPPED_CHARACTERS_FIELD_NUMBER: _ClassVar[int]
    tool_call_id: str
    display: str
    actions: _containers.RepeatedCompositeFieldContainer[DesktopAction]
    description: str
    bind_unmapped_characters: bool
    def __init__(self, tool_call_id: _Optional[str] = ..., display: _Optional[str] = ..., actions: _Optional[_Iterable[_Union[DesktopAction, _Mapping]]] = ..., description: _Optional[str] = ..., bind_unmapped_characters: _Optional[bool] = ...) -> None: ...

class PerformActionsResponse(_message.Message):
    __slots__ = ("tool_call_id", "action_count", "duration_ms", "screenshot", "cursor_position", "log", "error", "failed_action_index")
    TOOL_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    ACTION_COUNT_FIELD_NUMBER: _ClassVar[int]
    DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    SCREENSHOT_FIELD_NUMBER: _ClassVar[int]
    CURSOR_POSITION_FIELD_NUMBER: _ClassVar[int]
    LOG_FIELD_NUMBER: _ClassVar[int]
    ERROR_FIELD_NUMBER: _ClassVar[int]
    FAILED_ACTION_INDEX_FIELD_NUMBER: _ClassVar[int]
    tool_call_id: str
    action_count: int
    duration_ms: int
    screenshot: Screenshot
    cursor_position: Coordinate
    log: str
    error: str
    failed_action_index: int
    def __init__(self, tool_call_id: _Optional[str] = ..., action_count: _Optional[int] = ..., duration_ms: _Optional[int] = ..., screenshot: _Optional[_Union[Screenshot, _Mapping]] = ..., cursor_position: _Optional[_Union[Coordinate, _Mapping]] = ..., log: _Optional[str] = ..., error: _Optional[str] = ..., failed_action_index: _Optional[int] = ...) -> None: ...

class ScreenshotRequest(_message.Message):
    __slots__ = ("display",)
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    display: str
    def __init__(self, display: _Optional[str] = ...) -> None: ...

class ScreenshotResponse(_message.Message):
    __slots__ = ("screenshot",)
    SCREENSHOT_FIELD_NUMBER: _ClassVar[int]
    screenshot: Screenshot
    def __init__(self, screenshot: _Optional[_Union[Screenshot, _Mapping]] = ...) -> None: ...

class GetCursorPositionRequest(_message.Message):
    __slots__ = ("display",)
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    display: str
    def __init__(self, display: _Optional[str] = ...) -> None: ...

class GetCursorPositionResponse(_message.Message):
    __slots__ = ("cursor_position",)
    CURSOR_POSITION_FIELD_NUMBER: _ClassVar[int]
    cursor_position: Coordinate
    def __init__(self, cursor_position: _Optional[_Union[Coordinate, _Mapping]] = ...) -> None: ...

class GetClipboardRequest(_message.Message):
    __slots__ = ("display",)
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    display: str
    def __init__(self, display: _Optional[str] = ...) -> None: ...

class GetClipboardResponse(_message.Message):
    __slots__ = ("text",)
    TEXT_FIELD_NUMBER: _ClassVar[int]
    text: str
    def __init__(self, text: _Optional[str] = ...) -> None: ...

class SetClipboardRequest(_message.Message):
    __slots__ = ("display", "text")
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    display: str
    text: str
    def __init__(self, display: _Optional[str] = ..., text: _Optional[str] = ...) -> None: ...

class SetClipboardResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class GetDesktopCapabilitiesRequest(_message.Message):
    __slots__ = ("display",)
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    display: str
    def __init__(self, display: _Optional[str] = ...) -> None: ...

class GetDesktopCapabilitiesResponse(_message.Message):
    __slots__ = ("display_available", "screenshot", "pointer", "keyboard", "drag", "cursor_position", "clipboard", "browser", "vnc", "missing")
    DISPLAY_AVAILABLE_FIELD_NUMBER: _ClassVar[int]
    SCREENSHOT_FIELD_NUMBER: _ClassVar[int]
    POINTER_FIELD_NUMBER: _ClassVar[int]
    KEYBOARD_FIELD_NUMBER: _ClassVar[int]
    DRAG_FIELD_NUMBER: _ClassVar[int]
    CURSOR_POSITION_FIELD_NUMBER: _ClassVar[int]
    CLIPBOARD_FIELD_NUMBER: _ClassVar[int]
    BROWSER_FIELD_NUMBER: _ClassVar[int]
    VNC_FIELD_NUMBER: _ClassVar[int]
    MISSING_FIELD_NUMBER: _ClassVar[int]
    display_available: bool
    screenshot: bool
    pointer: bool
    keyboard: bool
    drag: bool
    cursor_position: bool
    clipboard: bool
    browser: bool
    vnc: bool
    missing: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, display_available: _Optional[bool] = ..., screenshot: _Optional[bool] = ..., pointer: _Optional[bool] = ..., keyboard: _Optional[bool] = ..., drag: _Optional[bool] = ..., cursor_position: _Optional[bool] = ..., clipboard: _Optional[bool] = ..., browser: _Optional[bool] = ..., vnc: _Optional[bool] = ..., missing: _Optional[_Iterable[str]] = ...) -> None: ...
