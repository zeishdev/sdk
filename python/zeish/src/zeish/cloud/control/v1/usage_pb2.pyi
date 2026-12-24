from google.protobuf import struct_pb2 as _struct_pb2
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class UsageRequest(_message.Message):
    __slots__ = ("organization_id", "sandbox_id", "to", "page", "page_size", "state")
    ORGANIZATION_ID_FIELD_NUMBER: _ClassVar[int]
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    PAGE_FIELD_NUMBER: _ClassVar[int]
    PAGE_SIZE_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    organization_id: str
    sandbox_id: str
    to: str
    page: int
    page_size: int
    state: str
    def __init__(self, organization_id: _Optional[str] = ..., sandbox_id: _Optional[str] = ..., to: _Optional[str] = ..., page: _Optional[int] = ..., page_size: _Optional[int] = ..., state: _Optional[str] = ..., **kwargs) -> None: ...

class UsageResponse(_message.Message):
    __slots__ = ("json",)
    JSON_FIELD_NUMBER: _ClassVar[int]
    json: _struct_pb2.Value
    def __init__(self, json: _Optional[_Union[_struct_pb2.Value, _Mapping]] = ...) -> None: ...
