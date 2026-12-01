from google.protobuf import struct_pb2 as _struct_pb2
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class InternetPolicyRequest(_message.Message):
    __slots__ = ("organization_id", "sandbox_id", "json", "template_id")
    ORGANIZATION_ID_FIELD_NUMBER: _ClassVar[int]
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    JSON_FIELD_NUMBER: _ClassVar[int]
    TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    organization_id: str
    sandbox_id: str
    json: str
    template_id: str
    def __init__(self, organization_id: _Optional[str] = ..., sandbox_id: _Optional[str] = ..., json: _Optional[str] = ..., template_id: _Optional[str] = ...) -> None: ...

class InternetPolicyResponse(_message.Message):
    __slots__ = ("json",)
    JSON_FIELD_NUMBER: _ClassVar[int]
    json: _struct_pb2.Value
    def __init__(self, json: _Optional[_Union[_struct_pb2.Value, _Mapping]] = ...) -> None: ...
