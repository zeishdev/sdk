from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class HandAuthority(_message.Message):
    __slots__ = ("session_id", "hand_name", "sandbox_id", "harness_epoch", "fence_generation", "harness_lease_token")
    SESSION_ID_FIELD_NUMBER: _ClassVar[int]
    HAND_NAME_FIELD_NUMBER: _ClassVar[int]
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    HARNESS_EPOCH_FIELD_NUMBER: _ClassVar[int]
    FENCE_GENERATION_FIELD_NUMBER: _ClassVar[int]
    HARNESS_LEASE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    session_id: str
    hand_name: str
    sandbox_id: str
    harness_epoch: int
    fence_generation: int
    harness_lease_token: bytes
    def __init__(self, session_id: _Optional[str] = ..., hand_name: _Optional[str] = ..., sandbox_id: _Optional[str] = ..., harness_epoch: _Optional[int] = ..., fence_generation: _Optional[int] = ..., harness_lease_token: _Optional[bytes] = ...) -> None: ...

class InvocationRef(_message.Message):
    __slots__ = ("invocation_id", "idempotency_key")
    INVOCATION_ID_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    invocation_id: str
    idempotency_key: str
    def __init__(self, invocation_id: _Optional[str] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class SessionContext(_message.Message):
    __slots__ = ("authority", "invocation")
    AUTHORITY_FIELD_NUMBER: _ClassVar[int]
    INVOCATION_FIELD_NUMBER: _ClassVar[int]
    authority: HandAuthority
    invocation: InvocationRef
    def __init__(self, authority: _Optional[_Union[HandAuthority, _Mapping]] = ..., invocation: _Optional[_Union[InvocationRef, _Mapping]] = ...) -> None: ...
