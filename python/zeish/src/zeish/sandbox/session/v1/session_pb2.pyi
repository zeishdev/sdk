from zeish.sandbox.session.v1 import context_pb2 as _context_pb2
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class SessionRejection(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SESSION_REJECTION_UNSPECIFIED: _ClassVar[SessionRejection]
    SESSION_REJECTION_GENERATION_MISMATCH: _ClassVar[SessionRejection]
    SESSION_REJECTION_STALE_EPOCH: _ClassVar[SessionRejection]
    SESSION_REJECTION_SESSION_MISMATCH: _ClassVar[SessionRejection]
    SESSION_REJECTION_HAND_TERMINAL: _ClassVar[SessionRejection]
    SESSION_REJECTION_BINDING_RETIRED: _ClassVar[SessionRejection]
    SESSION_REJECTION_INVALID_TOKEN: _ClassVar[SessionRejection]
    SESSION_REJECTION_NOT_OWNER: _ClassVar[SessionRejection]
    SESSION_REJECTION_IDEMPOTENCY_KEY_REUSED: _ClassVar[SessionRejection]
    SESSION_REJECTION_HAND_NOT_FENCED: _ClassVar[SessionRejection]
    SESSION_REJECTION_SESSION_REQUIRED: _ClassVar[SessionRejection]
    SESSION_REJECTION_MUTATION_IN_PROGRESS: _ClassVar[SessionRejection]
    SESSION_REJECTION_MUTATION_INDETERMINATE: _ClassVar[SessionRejection]

class InvocationState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    INVOCATION_STATE_UNSPECIFIED: _ClassVar[InvocationState]
    INVOCATION_STATE_SUCCEEDED: _ClassVar[InvocationState]
    INVOCATION_STATE_FAILED: _ClassVar[InvocationState]
    INVOCATION_STATE_INDETERMINATE: _ClassVar[InvocationState]
    INVOCATION_STATE_RESTORED_INDETERMINATE: _ClassVar[InvocationState]

class ReleaseDisposition(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    RELEASE_DISPOSITION_UNSPECIFIED: _ClassVar[ReleaseDisposition]
    RELEASE_DISPOSITION_DESTROY: _ClassVar[ReleaseDisposition]
    RELEASE_DISPOSITION_RETURN_TO_API: _ClassVar[ReleaseDisposition]
    RELEASE_DISPOSITION_RETAIN_SUSPENDED: _ClassVar[ReleaseDisposition]

class ControlMutationState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CONTROL_MUTATION_STATE_UNSPECIFIED: _ClassVar[ControlMutationState]
    CONTROL_MUTATION_STATE_PENDING: _ClassVar[ControlMutationState]
    CONTROL_MUTATION_STATE_INDETERMINATE: _ClassVar[ControlMutationState]
    CONTROL_MUTATION_STATE_COMPLETED: _ClassVar[ControlMutationState]
SESSION_REJECTION_UNSPECIFIED: SessionRejection
SESSION_REJECTION_GENERATION_MISMATCH: SessionRejection
SESSION_REJECTION_STALE_EPOCH: SessionRejection
SESSION_REJECTION_SESSION_MISMATCH: SessionRejection
SESSION_REJECTION_HAND_TERMINAL: SessionRejection
SESSION_REJECTION_BINDING_RETIRED: SessionRejection
SESSION_REJECTION_INVALID_TOKEN: SessionRejection
SESSION_REJECTION_NOT_OWNER: SessionRejection
SESSION_REJECTION_IDEMPOTENCY_KEY_REUSED: SessionRejection
SESSION_REJECTION_HAND_NOT_FENCED: SessionRejection
SESSION_REJECTION_SESSION_REQUIRED: SessionRejection
SESSION_REJECTION_MUTATION_IN_PROGRESS: SessionRejection
SESSION_REJECTION_MUTATION_INDETERMINATE: SessionRejection
INVOCATION_STATE_UNSPECIFIED: InvocationState
INVOCATION_STATE_SUCCEEDED: InvocationState
INVOCATION_STATE_FAILED: InvocationState
INVOCATION_STATE_INDETERMINATE: InvocationState
INVOCATION_STATE_RESTORED_INDETERMINATE: InvocationState
RELEASE_DISPOSITION_UNSPECIFIED: ReleaseDisposition
RELEASE_DISPOSITION_DESTROY: ReleaseDisposition
RELEASE_DISPOSITION_RETURN_TO_API: ReleaseDisposition
RELEASE_DISPOSITION_RETAIN_SUSPENDED: ReleaseDisposition
CONTROL_MUTATION_STATE_UNSPECIFIED: ControlMutationState
CONTROL_MUTATION_STATE_PENDING: ControlMutationState
CONTROL_MUTATION_STATE_INDETERMINATE: ControlMutationState
CONTROL_MUTATION_STATE_COMPLETED: ControlMutationState

class FenceHandRequest(_message.Message):
    __slots__ = ("authority", "hand_binding_id")
    AUTHORITY_FIELD_NUMBER: _ClassVar[int]
    HAND_BINDING_ID_FIELD_NUMBER: _ClassVar[int]
    authority: _context_pb2.HandAuthority
    hand_binding_id: str
    def __init__(self, authority: _Optional[_Union[_context_pb2.HandAuthority, _Mapping]] = ..., hand_binding_id: _Optional[str] = ...) -> None: ...

class HandFence(_message.Message):
    __slots__ = ("sandbox_id", "session_id", "hand_name", "hand_binding_id", "harness_epoch", "fence_generation", "terminal")
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_ID_FIELD_NUMBER: _ClassVar[int]
    HAND_NAME_FIELD_NUMBER: _ClassVar[int]
    HAND_BINDING_ID_FIELD_NUMBER: _ClassVar[int]
    HARNESS_EPOCH_FIELD_NUMBER: _ClassVar[int]
    FENCE_GENERATION_FIELD_NUMBER: _ClassVar[int]
    TERMINAL_FIELD_NUMBER: _ClassVar[int]
    sandbox_id: str
    session_id: str
    hand_name: str
    hand_binding_id: str
    harness_epoch: int
    fence_generation: int
    terminal: bool
    def __init__(self, sandbox_id: _Optional[str] = ..., session_id: _Optional[str] = ..., hand_name: _Optional[str] = ..., hand_binding_id: _Optional[str] = ..., harness_epoch: _Optional[int] = ..., fence_generation: _Optional[int] = ..., terminal: _Optional[bool] = ...) -> None: ...

class FenceHandResponse(_message.Message):
    __slots__ = ("fence",)
    FENCE_FIELD_NUMBER: _ClassVar[int]
    fence: HandFence
    def __init__(self, fence: _Optional[_Union[HandFence, _Mapping]] = ...) -> None: ...

class GetInvocationOutcomeRequest(_message.Message):
    __slots__ = ("authority", "idempotency_key")
    AUTHORITY_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    authority: _context_pb2.HandAuthority
    idempotency_key: str
    def __init__(self, authority: _Optional[_Union[_context_pb2.HandAuthority, _Mapping]] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class GetInvocationOutcomeResponse(_message.Message):
    __slots__ = ("idempotency_key", "execution_id", "state", "accepting_epoch", "accepting_generation", "hand_binding_id")
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    EXECUTION_ID_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    ACCEPTING_EPOCH_FIELD_NUMBER: _ClassVar[int]
    ACCEPTING_GENERATION_FIELD_NUMBER: _ClassVar[int]
    HAND_BINDING_ID_FIELD_NUMBER: _ClassVar[int]
    idempotency_key: str
    execution_id: str
    state: InvocationState
    accepting_epoch: int
    accepting_generation: int
    hand_binding_id: str
    def __init__(self, idempotency_key: _Optional[str] = ..., execution_id: _Optional[str] = ..., state: _Optional[_Union[InvocationState, str]] = ..., accepting_epoch: _Optional[int] = ..., accepting_generation: _Optional[int] = ..., hand_binding_id: _Optional[str] = ...) -> None: ...

class ReleaseHandRequest(_message.Message):
    __slots__ = ("authority", "disposition", "idempotency_key")
    AUTHORITY_FIELD_NUMBER: _ClassVar[int]
    DISPOSITION_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    authority: _context_pb2.HandAuthority
    disposition: ReleaseDisposition
    idempotency_key: str
    def __init__(self, authority: _Optional[_Union[_context_pb2.HandAuthority, _Mapping]] = ..., disposition: _Optional[_Union[ReleaseDisposition, str]] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class ReleaseHandResponse(_message.Message):
    __slots__ = ("sandbox_id", "hand_name", "hand_binding_id", "fence_generation", "disposition")
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    HAND_NAME_FIELD_NUMBER: _ClassVar[int]
    HAND_BINDING_ID_FIELD_NUMBER: _ClassVar[int]
    FENCE_GENERATION_FIELD_NUMBER: _ClassVar[int]
    DISPOSITION_FIELD_NUMBER: _ClassVar[int]
    sandbox_id: str
    hand_name: str
    hand_binding_id: str
    fence_generation: int
    disposition: ReleaseDisposition
    def __init__(self, sandbox_id: _Optional[str] = ..., hand_name: _Optional[str] = ..., hand_binding_id: _Optional[str] = ..., fence_generation: _Optional[int] = ..., disposition: _Optional[_Union[ReleaseDisposition, str]] = ...) -> None: ...

class OverrideReleaseHandRequest(_message.Message):
    __slots__ = ("sandbox_id", "hand_name", "reason", "idempotency_key")
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    HAND_NAME_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    sandbox_id: str
    hand_name: str
    reason: str
    idempotency_key: str
    def __init__(self, sandbox_id: _Optional[str] = ..., hand_name: _Optional[str] = ..., reason: _Optional[str] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class OverrideReleaseHandResponse(_message.Message):
    __slots__ = ("sandbox_id", "hand_name", "hand_binding_id", "fence_generation")
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    HAND_NAME_FIELD_NUMBER: _ClassVar[int]
    HAND_BINDING_ID_FIELD_NUMBER: _ClassVar[int]
    FENCE_GENERATION_FIELD_NUMBER: _ClassVar[int]
    sandbox_id: str
    hand_name: str
    hand_binding_id: str
    fence_generation: int
    def __init__(self, sandbox_id: _Optional[str] = ..., hand_name: _Optional[str] = ..., hand_binding_id: _Optional[str] = ..., fence_generation: _Optional[int] = ...) -> None: ...

class TerminateSessionRequest(_message.Message):
    __slots__ = ("sandbox_id", "session_id", "reason", "idempotency_key", "disposition")
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_ID_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    DISPOSITION_FIELD_NUMBER: _ClassVar[int]
    sandbox_id: str
    session_id: str
    reason: str
    idempotency_key: str
    disposition: ReleaseDisposition
    def __init__(self, sandbox_id: _Optional[str] = ..., session_id: _Optional[str] = ..., reason: _Optional[str] = ..., idempotency_key: _Optional[str] = ..., disposition: _Optional[_Union[ReleaseDisposition, str]] = ...) -> None: ...

class TerminateSessionResponse(_message.Message):
    __slots__ = ("terminated_hands", "disposition")
    TERMINATED_HANDS_FIELD_NUMBER: _ClassVar[int]
    DISPOSITION_FIELD_NUMBER: _ClassVar[int]
    terminated_hands: int
    disposition: ReleaseDisposition
    def __init__(self, terminated_hands: _Optional[int] = ..., disposition: _Optional[_Union[ReleaseDisposition, str]] = ...) -> None: ...

class GetControlMutationOutcomeRequest(_message.Message):
    __slots__ = ("authority", "idempotency_key", "actor", "organization_id", "target_session_id", "target_hand_name")
    AUTHORITY_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    ACTOR_FIELD_NUMBER: _ClassVar[int]
    ORGANIZATION_ID_FIELD_NUMBER: _ClassVar[int]
    TARGET_SESSION_ID_FIELD_NUMBER: _ClassVar[int]
    TARGET_HAND_NAME_FIELD_NUMBER: _ClassVar[int]
    authority: _context_pb2.HandAuthority
    idempotency_key: str
    actor: str
    organization_id: str
    target_session_id: str
    target_hand_name: str
    def __init__(self, authority: _Optional[_Union[_context_pb2.HandAuthority, _Mapping]] = ..., idempotency_key: _Optional[str] = ..., actor: _Optional[str] = ..., organization_id: _Optional[str] = ..., target_session_id: _Optional[str] = ..., target_hand_name: _Optional[str] = ...) -> None: ...

class GetControlMutationOutcomeResponse(_message.Message):
    __slots__ = ("state", "status_code", "response_body", "request_digest")
    STATE_FIELD_NUMBER: _ClassVar[int]
    STATUS_CODE_FIELD_NUMBER: _ClassVar[int]
    RESPONSE_BODY_FIELD_NUMBER: _ClassVar[int]
    REQUEST_DIGEST_FIELD_NUMBER: _ClassVar[int]
    state: ControlMutationState
    status_code: int
    response_body: bytes
    request_digest: str
    def __init__(self, state: _Optional[_Union[ControlMutationState, str]] = ..., status_code: _Optional[int] = ..., response_body: _Optional[bytes] = ..., request_digest: _Optional[str] = ...) -> None: ...
