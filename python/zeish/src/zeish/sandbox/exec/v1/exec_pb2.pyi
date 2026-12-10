from zeish.sandbox.session.v1 import context_pb2 as _context_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class ExecutionState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    EXECUTION_STATE_UNSPECIFIED: _ClassVar[ExecutionState]
    EXECUTION_STATE_RUNNING: _ClassVar[ExecutionState]
    EXECUTION_STATE_EXITED: _ClassVar[ExecutionState]
    EXECUTION_STATE_SIGNALED: _ClassVar[ExecutionState]
    EXECUTION_STATE_TIMED_OUT: _ClassVar[ExecutionState]
    EXECUTION_STATE_FAILED_TO_START: _ClassVar[ExecutionState]

class OutputStream(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OUTPUT_STREAM_UNSPECIFIED: _ClassVar[OutputStream]
    OUTPUT_STREAM_STDOUT: _ClassVar[OutputStream]
    OUTPUT_STREAM_STDERR: _ClassVar[OutputStream]

class Signal(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SIGNAL_UNSPECIFIED: _ClassVar[Signal]
    SIGNAL_TERM: _ClassVar[Signal]
    SIGNAL_KILL: _ClassVar[Signal]
    SIGNAL_INT: _ClassVar[Signal]
    SIGNAL_HUP: _ClassVar[Signal]
    SIGNAL_QUIT: _ClassVar[Signal]
EXECUTION_STATE_UNSPECIFIED: ExecutionState
EXECUTION_STATE_RUNNING: ExecutionState
EXECUTION_STATE_EXITED: ExecutionState
EXECUTION_STATE_SIGNALED: ExecutionState
EXECUTION_STATE_TIMED_OUT: ExecutionState
EXECUTION_STATE_FAILED_TO_START: ExecutionState
OUTPUT_STREAM_UNSPECIFIED: OutputStream
OUTPUT_STREAM_STDOUT: OutputStream
OUTPUT_STREAM_STDERR: OutputStream
SIGNAL_UNSPECIFIED: Signal
SIGNAL_TERM: Signal
SIGNAL_KILL: Signal
SIGNAL_INT: Signal
SIGNAL_HUP: Signal
SIGNAL_QUIT: Signal

class CommandSpec(_message.Message):
    __slots__ = ("argv", "shell", "working_dir", "env", "timeout_ms", "stdin", "label")
    class EnvEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ARGV_FIELD_NUMBER: _ClassVar[int]
    SHELL_FIELD_NUMBER: _ClassVar[int]
    WORKING_DIR_FIELD_NUMBER: _ClassVar[int]
    ENV_FIELD_NUMBER: _ClassVar[int]
    TIMEOUT_MS_FIELD_NUMBER: _ClassVar[int]
    STDIN_FIELD_NUMBER: _ClassVar[int]
    LABEL_FIELD_NUMBER: _ClassVar[int]
    argv: _containers.RepeatedScalarFieldContainer[str]
    shell: str
    working_dir: str
    env: _containers.ScalarMap[str, str]
    timeout_ms: int
    stdin: bytes
    label: str
    def __init__(self, argv: _Optional[_Iterable[str]] = ..., shell: _Optional[str] = ..., working_dir: _Optional[str] = ..., env: _Optional[_Mapping[str, str]] = ..., timeout_ms: _Optional[int] = ..., stdin: _Optional[bytes] = ..., label: _Optional[str] = ...) -> None: ...

class Execution(_message.Message):
    __slots__ = ("execution_id", "state", "exit_code", "term_signal", "started_at_unix_ms", "ended_at_unix_ms", "spec", "stdout_bytes", "stderr_bytes", "stdout_tail", "stderr_tail", "stdout_truncated", "stderr_truncated", "idempotency_key", "invocation_id")
    EXECUTION_ID_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    EXIT_CODE_FIELD_NUMBER: _ClassVar[int]
    TERM_SIGNAL_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_UNIX_MS_FIELD_NUMBER: _ClassVar[int]
    ENDED_AT_UNIX_MS_FIELD_NUMBER: _ClassVar[int]
    SPEC_FIELD_NUMBER: _ClassVar[int]
    STDOUT_BYTES_FIELD_NUMBER: _ClassVar[int]
    STDERR_BYTES_FIELD_NUMBER: _ClassVar[int]
    STDOUT_TAIL_FIELD_NUMBER: _ClassVar[int]
    STDERR_TAIL_FIELD_NUMBER: _ClassVar[int]
    STDOUT_TRUNCATED_FIELD_NUMBER: _ClassVar[int]
    STDERR_TRUNCATED_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    INVOCATION_ID_FIELD_NUMBER: _ClassVar[int]
    execution_id: str
    state: ExecutionState
    exit_code: int
    term_signal: int
    started_at_unix_ms: int
    ended_at_unix_ms: int
    spec: CommandSpec
    stdout_bytes: int
    stderr_bytes: int
    stdout_tail: bytes
    stderr_tail: bytes
    stdout_truncated: bool
    stderr_truncated: bool
    idempotency_key: str
    invocation_id: str
    def __init__(self, execution_id: _Optional[str] = ..., state: _Optional[_Union[ExecutionState, str]] = ..., exit_code: _Optional[int] = ..., term_signal: _Optional[int] = ..., started_at_unix_ms: _Optional[int] = ..., ended_at_unix_ms: _Optional[int] = ..., spec: _Optional[_Union[CommandSpec, _Mapping]] = ..., stdout_bytes: _Optional[int] = ..., stderr_bytes: _Optional[int] = ..., stdout_tail: _Optional[bytes] = ..., stderr_tail: _Optional[bytes] = ..., stdout_truncated: _Optional[bool] = ..., stderr_truncated: _Optional[bool] = ..., idempotency_key: _Optional[str] = ..., invocation_id: _Optional[str] = ...) -> None: ...

class OutputChunk(_message.Message):
    __slots__ = ("stream", "data", "offset")
    STREAM_FIELD_NUMBER: _ClassVar[int]
    DATA_FIELD_NUMBER: _ClassVar[int]
    OFFSET_FIELD_NUMBER: _ClassVar[int]
    stream: OutputStream
    data: bytes
    offset: int
    def __init__(self, stream: _Optional[_Union[OutputStream, str]] = ..., data: _Optional[bytes] = ..., offset: _Optional[int] = ...) -> None: ...

class RunStarted(_message.Message):
    __slots__ = ("execution_id", "started_at_unix_ms")
    EXECUTION_ID_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_UNIX_MS_FIELD_NUMBER: _ClassVar[int]
    execution_id: str
    started_at_unix_ms: int
    def __init__(self, execution_id: _Optional[str] = ..., started_at_unix_ms: _Optional[int] = ...) -> None: ...

class RunExited(_message.Message):
    __slots__ = ("state", "exit_code", "term_signal", "ended_at_unix_ms", "output_truncated")
    STATE_FIELD_NUMBER: _ClassVar[int]
    EXIT_CODE_FIELD_NUMBER: _ClassVar[int]
    TERM_SIGNAL_FIELD_NUMBER: _ClassVar[int]
    ENDED_AT_UNIX_MS_FIELD_NUMBER: _ClassVar[int]
    OUTPUT_TRUNCATED_FIELD_NUMBER: _ClassVar[int]
    state: ExecutionState
    exit_code: int
    term_signal: int
    ended_at_unix_ms: int
    output_truncated: bool
    def __init__(self, state: _Optional[_Union[ExecutionState, str]] = ..., exit_code: _Optional[int] = ..., term_signal: _Optional[int] = ..., ended_at_unix_ms: _Optional[int] = ..., output_truncated: _Optional[bool] = ...) -> None: ...

class ExecEvent(_message.Message):
    __slots__ = ("started", "output", "exited")
    STARTED_FIELD_NUMBER: _ClassVar[int]
    OUTPUT_FIELD_NUMBER: _ClassVar[int]
    EXITED_FIELD_NUMBER: _ClassVar[int]
    started: RunStarted
    output: OutputChunk
    exited: RunExited
    def __init__(self, started: _Optional[_Union[RunStarted, _Mapping]] = ..., output: _Optional[_Union[OutputChunk, _Mapping]] = ..., exited: _Optional[_Union[RunExited, _Mapping]] = ...) -> None: ...

class RunRequest(_message.Message):
    __slots__ = ("spec", "combine_output", "session")
    SPEC_FIELD_NUMBER: _ClassVar[int]
    COMBINE_OUTPUT_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    spec: CommandSpec
    combine_output: bool
    session: _context_pb2.SessionContext
    def __init__(self, spec: _Optional[_Union[CommandSpec, _Mapping]] = ..., combine_output: _Optional[bool] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class RunResponse(_message.Message):
    __slots__ = ("event",)
    EVENT_FIELD_NUMBER: _ClassVar[int]
    event: ExecEvent
    def __init__(self, event: _Optional[_Union[ExecEvent, _Mapping]] = ...) -> None: ...

class StartRequest(_message.Message):
    __slots__ = ("spec", "session")
    SPEC_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    spec: CommandSpec
    session: _context_pb2.SessionContext
    def __init__(self, spec: _Optional[_Union[CommandSpec, _Mapping]] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class StartResponse(_message.Message):
    __slots__ = ("execution",)
    EXECUTION_FIELD_NUMBER: _ClassVar[int]
    execution: Execution
    def __init__(self, execution: _Optional[_Union[Execution, _Mapping]] = ...) -> None: ...

class GetRequest(_message.Message):
    __slots__ = ("execution_id", "session")
    EXECUTION_ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    execution_id: str
    session: _context_pb2.SessionContext
    def __init__(self, execution_id: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class GetResponse(_message.Message):
    __slots__ = ("execution",)
    EXECUTION_FIELD_NUMBER: _ClassVar[int]
    execution: Execution
    def __init__(self, execution: _Optional[_Union[Execution, _Mapping]] = ...) -> None: ...

class ListRequest(_message.Message):
    __slots__ = ("running_only", "label", "session")
    RUNNING_ONLY_FIELD_NUMBER: _ClassVar[int]
    LABEL_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    running_only: bool
    label: str
    session: _context_pb2.SessionContext
    def __init__(self, running_only: _Optional[bool] = ..., label: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class ListResponse(_message.Message):
    __slots__ = ("executions",)
    EXECUTIONS_FIELD_NUMBER: _ClassVar[int]
    executions: _containers.RepeatedCompositeFieldContainer[Execution]
    def __init__(self, executions: _Optional[_Iterable[_Union[Execution, _Mapping]]] = ...) -> None: ...

class WaitRequest(_message.Message):
    __slots__ = ("execution_id", "deadline_ms", "session")
    EXECUTION_ID_FIELD_NUMBER: _ClassVar[int]
    DEADLINE_MS_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    execution_id: str
    deadline_ms: int
    session: _context_pb2.SessionContext
    def __init__(self, execution_id: _Optional[str] = ..., deadline_ms: _Optional[int] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class WaitResponse(_message.Message):
    __slots__ = ("execution",)
    EXECUTION_FIELD_NUMBER: _ClassVar[int]
    execution: Execution
    def __init__(self, execution: _Optional[_Union[Execution, _Mapping]] = ...) -> None: ...

class AttachRequest(_message.Message):
    __slots__ = ("execution_id", "from_offset", "combine_output", "session")
    EXECUTION_ID_FIELD_NUMBER: _ClassVar[int]
    FROM_OFFSET_FIELD_NUMBER: _ClassVar[int]
    COMBINE_OUTPUT_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    execution_id: str
    from_offset: int
    combine_output: bool
    session: _context_pb2.SessionContext
    def __init__(self, execution_id: _Optional[str] = ..., from_offset: _Optional[int] = ..., combine_output: _Optional[bool] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class AttachResponse(_message.Message):
    __slots__ = ("event",)
    EVENT_FIELD_NUMBER: _ClassVar[int]
    event: ExecEvent
    def __init__(self, event: _Optional[_Union[ExecEvent, _Mapping]] = ...) -> None: ...

class SendInputRequest(_message.Message):
    __slots__ = ("execution_id", "data", "close_stdin", "session", "control_sequence")
    EXECUTION_ID_FIELD_NUMBER: _ClassVar[int]
    DATA_FIELD_NUMBER: _ClassVar[int]
    CLOSE_STDIN_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    CONTROL_SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    execution_id: str
    data: bytes
    close_stdin: bool
    session: _context_pb2.SessionContext
    control_sequence: int
    def __init__(self, execution_id: _Optional[str] = ..., data: _Optional[bytes] = ..., close_stdin: _Optional[bool] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ..., control_sequence: _Optional[int] = ...) -> None: ...

class SendInputResponse(_message.Message):
    __slots__ = ("stdin_bytes",)
    STDIN_BYTES_FIELD_NUMBER: _ClassVar[int]
    stdin_bytes: int
    def __init__(self, stdin_bytes: _Optional[int] = ...) -> None: ...

class SignalRequest(_message.Message):
    __slots__ = ("execution_id", "signal", "session", "control_sequence")
    EXECUTION_ID_FIELD_NUMBER: _ClassVar[int]
    SIGNAL_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    CONTROL_SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    execution_id: str
    signal: Signal
    session: _context_pb2.SessionContext
    control_sequence: int
    def __init__(self, execution_id: _Optional[str] = ..., signal: _Optional[_Union[Signal, str]] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ..., control_sequence: _Optional[int] = ...) -> None: ...

class SignalResponse(_message.Message):
    __slots__ = ("execution",)
    EXECUTION_FIELD_NUMBER: _ClassVar[int]
    execution: Execution
    def __init__(self, execution: _Optional[_Union[Execution, _Mapping]] = ...) -> None: ...

class TerminalSize(_message.Message):
    __slots__ = ("cols", "rows")
    COLS_FIELD_NUMBER: _ClassVar[int]
    ROWS_FIELD_NUMBER: _ClassVar[int]
    cols: int
    rows: int
    def __init__(self, cols: _Optional[int] = ..., rows: _Optional[int] = ...) -> None: ...

class OpenTerminalRequest(_message.Message):
    __slots__ = ("open", "stdin", "resize", "refresh", "session", "control_sequence")
    OPEN_FIELD_NUMBER: _ClassVar[int]
    STDIN_FIELD_NUMBER: _ClassVar[int]
    RESIZE_FIELD_NUMBER: _ClassVar[int]
    REFRESH_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    CONTROL_SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    open: CommandSpec
    stdin: bytes
    resize: TerminalSize
    refresh: RefreshStreamAuthority
    session: _context_pb2.SessionContext
    control_sequence: int
    def __init__(self, open: _Optional[_Union[CommandSpec, _Mapping]] = ..., stdin: _Optional[bytes] = ..., resize: _Optional[_Union[TerminalSize, _Mapping]] = ..., refresh: _Optional[_Union[RefreshStreamAuthority, _Mapping]] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ..., control_sequence: _Optional[int] = ...) -> None: ...

class RefreshStreamAuthority(_message.Message):
    __slots__ = ("harness_lease_token",)
    HARNESS_LEASE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    harness_lease_token: bytes
    def __init__(self, harness_lease_token: _Optional[bytes] = ...) -> None: ...

class OpenTerminalResponse(_message.Message):
    __slots__ = ("data", "exited")
    DATA_FIELD_NUMBER: _ClassVar[int]
    EXITED_FIELD_NUMBER: _ClassVar[int]
    data: bytes
    exited: RunExited
    def __init__(self, data: _Optional[bytes] = ..., exited: _Optional[_Union[RunExited, _Mapping]] = ...) -> None: ...
