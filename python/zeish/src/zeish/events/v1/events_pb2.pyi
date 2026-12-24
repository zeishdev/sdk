from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class EventKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    EVENT_KIND_UNSPECIFIED: _ClassVar[EventKind]
    EVENT_KIND_SANDBOX_CREATED: _ClassVar[EventKind]
    EVENT_KIND_RUNTIME_STARTING: _ClassVar[EventKind]
    EVENT_KIND_RUNTIME_READY: _ClassVar[EventKind]
    EVENT_KIND_RUNTIME_FAILED: _ClassVar[EventKind]
    EVENT_KIND_ACCESS_GRANTED: _ClassVar[EventKind]
    EVENT_KIND_DESKTOP_READY: _ClassVar[EventKind]
    EVENT_KIND_DESKTOP_UNAVAILABLE: _ClassVar[EventKind]
    EVENT_KIND_DESKTOP_ACTION_FAILED: _ClassVar[EventKind]
    EVENT_KIND_WINDOW_SPAWNED: _ClassVar[EventKind]
    EVENT_KIND_WINDOW_CLOSED: _ClassVar[EventKind]
    EVENT_KIND_EXECUTION_STARTED: _ClassVar[EventKind]
    EVENT_KIND_EXECUTION_OUTPUT: _ClassVar[EventKind]
    EVENT_KIND_EXECUTION_EXITED: _ClassVar[EventKind]
    EVENT_KIND_SCREEN_RECORD_STARTED: _ClassVar[EventKind]
    EVENT_KIND_SCREEN_RECORD_STOPPED: _ClassVar[EventKind]
    EVENT_KIND_SNAPSHOT_CREATED: _ClassVar[EventKind]
    EVENT_KIND_SANDBOX_STOPPED: _ClassVar[EventKind]
    EVENT_KIND_SANDBOX_DESTROYED: _ClassVar[EventKind]
EVENT_KIND_UNSPECIFIED: EventKind
EVENT_KIND_SANDBOX_CREATED: EventKind
EVENT_KIND_RUNTIME_STARTING: EventKind
EVENT_KIND_RUNTIME_READY: EventKind
EVENT_KIND_RUNTIME_FAILED: EventKind
EVENT_KIND_ACCESS_GRANTED: EventKind
EVENT_KIND_DESKTOP_READY: EventKind
EVENT_KIND_DESKTOP_UNAVAILABLE: EventKind
EVENT_KIND_DESKTOP_ACTION_FAILED: EventKind
EVENT_KIND_WINDOW_SPAWNED: EventKind
EVENT_KIND_WINDOW_CLOSED: EventKind
EVENT_KIND_EXECUTION_STARTED: EventKind
EVENT_KIND_EXECUTION_OUTPUT: EventKind
EVENT_KIND_EXECUTION_EXITED: EventKind
EVENT_KIND_SCREEN_RECORD_STARTED: EventKind
EVENT_KIND_SCREEN_RECORD_STOPPED: EventKind
EVENT_KIND_SNAPSHOT_CREATED: EventKind
EVENT_KIND_SANDBOX_STOPPED: EventKind
EVENT_KIND_SANDBOX_DESTROYED: EventKind

class WatchEventsResponse(_message.Message):
    __slots__ = ("event",)
    EVENT_FIELD_NUMBER: _ClassVar[int]
    event: Event
    def __init__(self, event: _Optional[_Union[Event, _Mapping]] = ...) -> None: ...

class Event(_message.Message):
    __slots__ = ("kind", "sandbox_id", "runtime_id", "operation_id", "timestamp_unix_ms", "trace_id", "display", "message", "attributes")
    class AttributesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    KIND_FIELD_NUMBER: _ClassVar[int]
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    RUNTIME_ID_FIELD_NUMBER: _ClassVar[int]
    OPERATION_ID_FIELD_NUMBER: _ClassVar[int]
    TIMESTAMP_UNIX_MS_FIELD_NUMBER: _ClassVar[int]
    TRACE_ID_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    ATTRIBUTES_FIELD_NUMBER: _ClassVar[int]
    kind: EventKind
    sandbox_id: str
    runtime_id: str
    operation_id: str
    timestamp_unix_ms: int
    trace_id: str
    display: str
    message: str
    attributes: _containers.ScalarMap[str, str]
    def __init__(self, kind: _Optional[_Union[EventKind, str]] = ..., sandbox_id: _Optional[str] = ..., runtime_id: _Optional[str] = ..., operation_id: _Optional[str] = ..., timestamp_unix_ms: _Optional[int] = ..., trace_id: _Optional[str] = ..., display: _Optional[str] = ..., message: _Optional[str] = ..., attributes: _Optional[_Mapping[str, str]] = ...) -> None: ...

class WatchEventsRequest(_message.Message):
    __slots__ = ("sandbox_id", "after_cursor")
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    AFTER_CURSOR_FIELD_NUMBER: _ClassVar[int]
    sandbox_id: str
    after_cursor: str
    def __init__(self, sandbox_id: _Optional[str] = ..., after_cursor: _Optional[str] = ...) -> None: ...
