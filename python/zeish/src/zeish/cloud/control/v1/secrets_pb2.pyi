from google.protobuf import struct_pb2 as _struct_pb2
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class SecretsRequest(_message.Message):
    __slots__ = ("organization_id", "secret_id", "sandbox_id", "grant_id", "json", "operation")
    ORGANIZATION_ID_FIELD_NUMBER: _ClassVar[int]
    SECRET_ID_FIELD_NUMBER: _ClassVar[int]
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    GRANT_ID_FIELD_NUMBER: _ClassVar[int]
    JSON_FIELD_NUMBER: _ClassVar[int]
    OPERATION_FIELD_NUMBER: _ClassVar[int]
    organization_id: str
    secret_id: str
    sandbox_id: str
    grant_id: str
    json: str
    operation: str
    def __init__(self, organization_id: _Optional[str] = ..., secret_id: _Optional[str] = ..., sandbox_id: _Optional[str] = ..., grant_id: _Optional[str] = ..., json: _Optional[str] = ..., operation: _Optional[str] = ...) -> None: ...

class SecretsResponse(_message.Message):
    __slots__ = ("json",)
    JSON_FIELD_NUMBER: _ClassVar[int]
    json: _struct_pb2.Value
    def __init__(self, json: _Optional[_Union[_struct_pb2.Value, _Mapping]] = ...) -> None: ...
