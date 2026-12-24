from google.protobuf import struct_pb2 as _struct_pb2
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class SupportRequest(_message.Message):
    __slots__ = ("ticket_id", "subject", "body", "sandbox_id", "status", "internal", "page", "page_size", "query", "start", "end", "cursor", "histogram_buckets", "ascending")
    TICKET_ID_FIELD_NUMBER: _ClassVar[int]
    SUBJECT_FIELD_NUMBER: _ClassVar[int]
    BODY_FIELD_NUMBER: _ClassVar[int]
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    INTERNAL_FIELD_NUMBER: _ClassVar[int]
    PAGE_FIELD_NUMBER: _ClassVar[int]
    PAGE_SIZE_FIELD_NUMBER: _ClassVar[int]
    QUERY_FIELD_NUMBER: _ClassVar[int]
    START_FIELD_NUMBER: _ClassVar[int]
    END_FIELD_NUMBER: _ClassVar[int]
    CURSOR_FIELD_NUMBER: _ClassVar[int]
    HISTOGRAM_BUCKETS_FIELD_NUMBER: _ClassVar[int]
    ASCENDING_FIELD_NUMBER: _ClassVar[int]
    ticket_id: str
    subject: str
    body: str
    sandbox_id: str
    status: str
    internal: bool
    page: int
    page_size: int
    query: str
    start: str
    end: str
    cursor: str
    histogram_buckets: int
    ascending: bool
    def __init__(self, ticket_id: _Optional[str] = ..., subject: _Optional[str] = ..., body: _Optional[str] = ..., sandbox_id: _Optional[str] = ..., status: _Optional[str] = ..., internal: _Optional[bool] = ..., page: _Optional[int] = ..., page_size: _Optional[int] = ..., query: _Optional[str] = ..., start: _Optional[str] = ..., end: _Optional[str] = ..., cursor: _Optional[str] = ..., histogram_buckets: _Optional[int] = ..., ascending: _Optional[bool] = ...) -> None: ...

class SupportResponse(_message.Message):
    __slots__ = ("json",)
    JSON_FIELD_NUMBER: _ClassVar[int]
    json: _struct_pb2.Value
    def __init__(self, json: _Optional[_Union[_struct_pb2.Value, _Mapping]] = ...) -> None: ...

class UploadSupportAttachmentRequest(_message.Message):
    __slots__ = ("ticket_id", "message_id", "file_name", "content")
    TICKET_ID_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_ID_FIELD_NUMBER: _ClassVar[int]
    FILE_NAME_FIELD_NUMBER: _ClassVar[int]
    CONTENT_FIELD_NUMBER: _ClassVar[int]
    ticket_id: str
    message_id: str
    file_name: str
    content: bytes
    def __init__(self, ticket_id: _Optional[str] = ..., message_id: _Optional[str] = ..., file_name: _Optional[str] = ..., content: _Optional[bytes] = ...) -> None: ...

class DownloadSupportAttachmentRequest(_message.Message):
    __slots__ = ("attachment_id",)
    ATTACHMENT_ID_FIELD_NUMBER: _ClassVar[int]
    attachment_id: str
    def __init__(self, attachment_id: _Optional[str] = ...) -> None: ...

class SupportAttachmentContent(_message.Message):
    __slots__ = ("file_name", "content_type", "content")
    FILE_NAME_FIELD_NUMBER: _ClassVar[int]
    CONTENT_TYPE_FIELD_NUMBER: _ClassVar[int]
    CONTENT_FIELD_NUMBER: _ClassVar[int]
    file_name: str
    content_type: str
    content: bytes
    def __init__(self, file_name: _Optional[str] = ..., content_type: _Optional[str] = ..., content: _Optional[bytes] = ...) -> None: ...
