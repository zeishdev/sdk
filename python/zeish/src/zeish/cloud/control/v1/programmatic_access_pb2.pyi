from google.protobuf import struct_pb2 as _struct_pb2
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class ProgrammaticAccessRequest(_message.Message):
    __slots__ = ("api_key_id", "mapping_id", "provider", "json")
    API_KEY_ID_FIELD_NUMBER: _ClassVar[int]
    MAPPING_ID_FIELD_NUMBER: _ClassVar[int]
    PROVIDER_FIELD_NUMBER: _ClassVar[int]
    JSON_FIELD_NUMBER: _ClassVar[int]
    api_key_id: str
    mapping_id: str
    provider: str
    json: str
    def __init__(self, api_key_id: _Optional[str] = ..., mapping_id: _Optional[str] = ..., provider: _Optional[str] = ..., json: _Optional[str] = ...) -> None: ...

class ProgrammaticAccessResponse(_message.Message):
    __slots__ = ("json",)
    JSON_FIELD_NUMBER: _ClassVar[int]
    json: _struct_pb2.Value
    def __init__(self, json: _Optional[_Union[_struct_pb2.Value, _Mapping]] = ...) -> None: ...
