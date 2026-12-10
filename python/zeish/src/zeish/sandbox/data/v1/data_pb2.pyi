from zeish.sandbox.session.v1 import context_pb2 as _context_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class FileType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    FILE_TYPE_UNSPECIFIED: _ClassVar[FileType]
    FILE_TYPE_FILE: _ClassVar[FileType]
    FILE_TYPE_DIRECTORY: _ClassVar[FileType]
    FILE_TYPE_SYMLINK: _ClassVar[FileType]

class ArtifactChangeKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ARTIFACT_CHANGE_KIND_UNSPECIFIED: _ClassVar[ArtifactChangeKind]
    ARTIFACT_CHANGE_KIND_ADDED: _ClassVar[ArtifactChangeKind]
    ARTIFACT_CHANGE_KIND_MODIFIED: _ClassVar[ArtifactChangeKind]
    ARTIFACT_CHANGE_KIND_DELETED: _ClassVar[ArtifactChangeKind]
FILE_TYPE_UNSPECIFIED: FileType
FILE_TYPE_FILE: FileType
FILE_TYPE_DIRECTORY: FileType
FILE_TYPE_SYMLINK: FileType
ARTIFACT_CHANGE_KIND_UNSPECIFIED: ArtifactChangeKind
ARTIFACT_CHANGE_KIND_ADDED: ArtifactChangeKind
ARTIFACT_CHANGE_KIND_MODIFIED: ArtifactChangeKind
ARTIFACT_CHANGE_KIND_DELETED: ArtifactChangeKind

class FileMetadata(_message.Message):
    __slots__ = ("path", "name", "type", "size_bytes", "mode", "modified_at_unix_ms", "symlink_target")
    PATH_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    TYPE_FIELD_NUMBER: _ClassVar[int]
    SIZE_BYTES_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    MODIFIED_AT_UNIX_MS_FIELD_NUMBER: _ClassVar[int]
    SYMLINK_TARGET_FIELD_NUMBER: _ClassVar[int]
    path: str
    name: str
    type: FileType
    size_bytes: int
    mode: int
    modified_at_unix_ms: int
    symlink_target: str
    def __init__(self, path: _Optional[str] = ..., name: _Optional[str] = ..., type: _Optional[_Union[FileType, str]] = ..., size_bytes: _Optional[int] = ..., mode: _Optional[int] = ..., modified_at_unix_ms: _Optional[int] = ..., symlink_target: _Optional[str] = ...) -> None: ...

class StatPathRequest(_message.Message):
    __slots__ = ("path", "session")
    PATH_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    path: str
    session: _context_pb2.SessionContext
    def __init__(self, path: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class StatPathResponse(_message.Message):
    __slots__ = ("metadata",)
    METADATA_FIELD_NUMBER: _ClassVar[int]
    metadata: FileMetadata
    def __init__(self, metadata: _Optional[_Union[FileMetadata, _Mapping]] = ...) -> None: ...

class ReadFileRequest(_message.Message):
    __slots__ = ("path", "offset", "limit", "session")
    PATH_FIELD_NUMBER: _ClassVar[int]
    OFFSET_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    path: str
    offset: int
    limit: int
    session: _context_pb2.SessionContext
    def __init__(self, path: _Optional[str] = ..., offset: _Optional[int] = ..., limit: _Optional[int] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class ReadFileResponse(_message.Message):
    __slots__ = ("data", "metadata")
    DATA_FIELD_NUMBER: _ClassVar[int]
    METADATA_FIELD_NUMBER: _ClassVar[int]
    data: bytes
    metadata: FileMetadata
    def __init__(self, data: _Optional[bytes] = ..., metadata: _Optional[_Union[FileMetadata, _Mapping]] = ...) -> None: ...

class ReadFileStreamRequest(_message.Message):
    __slots__ = ("path", "offset", "limit", "session")
    PATH_FIELD_NUMBER: _ClassVar[int]
    OFFSET_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    path: str
    offset: int
    limit: int
    session: _context_pb2.SessionContext
    def __init__(self, path: _Optional[str] = ..., offset: _Optional[int] = ..., limit: _Optional[int] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class ReadFileStreamResponse(_message.Message):
    __slots__ = ("data", "offset", "eof")
    DATA_FIELD_NUMBER: _ClassVar[int]
    OFFSET_FIELD_NUMBER: _ClassVar[int]
    EOF_FIELD_NUMBER: _ClassVar[int]
    data: bytes
    offset: int
    eof: bool
    def __init__(self, data: _Optional[bytes] = ..., offset: _Optional[int] = ..., eof: _Optional[bool] = ...) -> None: ...

class WriteFileRequest(_message.Message):
    __slots__ = ("path", "data", "create_parents", "append", "mode", "session")
    PATH_FIELD_NUMBER: _ClassVar[int]
    DATA_FIELD_NUMBER: _ClassVar[int]
    CREATE_PARENTS_FIELD_NUMBER: _ClassVar[int]
    APPEND_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    path: str
    data: bytes
    create_parents: bool
    append: bool
    mode: int
    session: _context_pb2.SessionContext
    def __init__(self, path: _Optional[str] = ..., data: _Optional[bytes] = ..., create_parents: _Optional[bool] = ..., append: _Optional[bool] = ..., mode: _Optional[int] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class WriteFileResponse(_message.Message):
    __slots__ = ("metadata",)
    METADATA_FIELD_NUMBER: _ClassVar[int]
    metadata: FileMetadata
    def __init__(self, metadata: _Optional[_Union[FileMetadata, _Mapping]] = ...) -> None: ...

class WriteFileStreamRequest(_message.Message):
    __slots__ = ("path", "data", "offset", "eof", "create_parents", "append", "mode", "session")
    PATH_FIELD_NUMBER: _ClassVar[int]
    DATA_FIELD_NUMBER: _ClassVar[int]
    OFFSET_FIELD_NUMBER: _ClassVar[int]
    EOF_FIELD_NUMBER: _ClassVar[int]
    CREATE_PARENTS_FIELD_NUMBER: _ClassVar[int]
    APPEND_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    path: str
    data: bytes
    offset: int
    eof: bool
    create_parents: bool
    append: bool
    mode: int
    session: _context_pb2.SessionContext
    def __init__(self, path: _Optional[str] = ..., data: _Optional[bytes] = ..., offset: _Optional[int] = ..., eof: _Optional[bool] = ..., create_parents: _Optional[bool] = ..., append: _Optional[bool] = ..., mode: _Optional[int] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class WriteFileStreamResponse(_message.Message):
    __slots__ = ("metadata",)
    METADATA_FIELD_NUMBER: _ClassVar[int]
    metadata: FileMetadata
    def __init__(self, metadata: _Optional[_Union[FileMetadata, _Mapping]] = ...) -> None: ...

class ListDirectoryRequest(_message.Message):
    __slots__ = ("path", "recursive", "max_depth", "session")
    PATH_FIELD_NUMBER: _ClassVar[int]
    RECURSIVE_FIELD_NUMBER: _ClassVar[int]
    MAX_DEPTH_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    path: str
    recursive: bool
    max_depth: int
    session: _context_pb2.SessionContext
    def __init__(self, path: _Optional[str] = ..., recursive: _Optional[bool] = ..., max_depth: _Optional[int] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class ListDirectoryResponse(_message.Message):
    __slots__ = ("entries",)
    ENTRIES_FIELD_NUMBER: _ClassVar[int]
    entries: _containers.RepeatedCompositeFieldContainer[FileMetadata]
    def __init__(self, entries: _Optional[_Iterable[_Union[FileMetadata, _Mapping]]] = ...) -> None: ...

class MakeDirectoryRequest(_message.Message):
    __slots__ = ("path", "parents", "mode", "session")
    PATH_FIELD_NUMBER: _ClassVar[int]
    PARENTS_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    path: str
    parents: bool
    mode: int
    session: _context_pb2.SessionContext
    def __init__(self, path: _Optional[str] = ..., parents: _Optional[bool] = ..., mode: _Optional[int] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class MakeDirectoryResponse(_message.Message):
    __slots__ = ("metadata",)
    METADATA_FIELD_NUMBER: _ClassVar[int]
    metadata: FileMetadata
    def __init__(self, metadata: _Optional[_Union[FileMetadata, _Mapping]] = ...) -> None: ...

class RemovePathRequest(_message.Message):
    __slots__ = ("path", "recursive", "session")
    PATH_FIELD_NUMBER: _ClassVar[int]
    RECURSIVE_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    path: str
    recursive: bool
    session: _context_pb2.SessionContext
    def __init__(self, path: _Optional[str] = ..., recursive: _Optional[bool] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class RemovePathResponse(_message.Message):
    __slots__ = ("removed",)
    REMOVED_FIELD_NUMBER: _ClassVar[int]
    removed: bool
    def __init__(self, removed: _Optional[bool] = ...) -> None: ...

class RenamePathRequest(_message.Message):
    __slots__ = ("source_path", "destination_path", "overwrite", "session")
    SOURCE_PATH_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_PATH_FIELD_NUMBER: _ClassVar[int]
    OVERWRITE_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    source_path: str
    destination_path: str
    overwrite: bool
    session: _context_pb2.SessionContext
    def __init__(self, source_path: _Optional[str] = ..., destination_path: _Optional[str] = ..., overwrite: _Optional[bool] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class RenamePathResponse(_message.Message):
    __slots__ = ("metadata",)
    METADATA_FIELD_NUMBER: _ClassVar[int]
    metadata: FileMetadata
    def __init__(self, metadata: _Optional[_Union[FileMetadata, _Mapping]] = ...) -> None: ...

class GetWorkspaceChangesHashRequest(_message.Message):
    __slots__ = ("path", "session")
    PATH_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    path: str
    session: _context_pb2.SessionContext
    def __init__(self, path: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class GetWorkspaceChangesHashResponse(_message.Message):
    __slots__ = ("hash", "file_count")
    HASH_FIELD_NUMBER: _ClassVar[int]
    FILE_COUNT_FIELD_NUMBER: _ClassVar[int]
    hash: str
    file_count: int
    def __init__(self, hash: _Optional[str] = ..., file_count: _Optional[int] = ...) -> None: ...

class ArtifactChange(_message.Message):
    __slots__ = ("path", "kind", "size_bytes", "modified_at_unix_ms")
    PATH_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    SIZE_BYTES_FIELD_NUMBER: _ClassVar[int]
    MODIFIED_AT_UNIX_MS_FIELD_NUMBER: _ClassVar[int]
    path: str
    kind: ArtifactChangeKind
    size_bytes: int
    modified_at_unix_ms: int
    def __init__(self, path: _Optional[str] = ..., kind: _Optional[_Union[ArtifactChangeKind, str]] = ..., size_bytes: _Optional[int] = ..., modified_at_unix_ms: _Optional[int] = ...) -> None: ...

class GetDiffRequest(_message.Message):
    __slots__ = ("path", "refresh_baseline", "session")
    PATH_FIELD_NUMBER: _ClassVar[int]
    REFRESH_BASELINE_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    path: str
    refresh_baseline: bool
    session: _context_pb2.SessionContext
    def __init__(self, path: _Optional[str] = ..., refresh_baseline: _Optional[bool] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class GetDiffResponse(_message.Message):
    __slots__ = ("changes", "baseline_created")
    CHANGES_FIELD_NUMBER: _ClassVar[int]
    BASELINE_CREATED_FIELD_NUMBER: _ClassVar[int]
    changes: _containers.RepeatedCompositeFieldContainer[ArtifactChange]
    baseline_created: bool
    def __init__(self, changes: _Optional[_Iterable[_Union[ArtifactChange, _Mapping]]] = ..., baseline_created: _Optional[bool] = ...) -> None: ...

class BatchGetDiffRequest(_message.Message):
    __slots__ = ("paths", "refresh_baseline", "session")
    PATHS_FIELD_NUMBER: _ClassVar[int]
    REFRESH_BASELINE_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    paths: _containers.RepeatedScalarFieldContainer[str]
    refresh_baseline: bool
    session: _context_pb2.SessionContext
    def __init__(self, paths: _Optional[_Iterable[str]] = ..., refresh_baseline: _Optional[bool] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class BatchGetDiffResponse(_message.Message):
    __slots__ = ("results",)
    class ResultsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: GetDiffResponse
        def __init__(self, key: _Optional[str] = ..., value: _Optional[_Union[GetDiffResponse, _Mapping]] = ...) -> None: ...
    RESULTS_FIELD_NUMBER: _ClassVar[int]
    results: _containers.MessageMap[str, GetDiffResponse]
    def __init__(self, results: _Optional[_Mapping[str, GetDiffResponse]] = ...) -> None: ...

class ListArtifactsRequest(_message.Message):
    __slots__ = ("path", "session")
    PATH_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    path: str
    session: _context_pb2.SessionContext
    def __init__(self, path: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class ListArtifactsResponse(_message.Message):
    __slots__ = ("entries",)
    ENTRIES_FIELD_NUMBER: _ClassVar[int]
    entries: _containers.RepeatedCompositeFieldContainer[FileMetadata]
    def __init__(self, entries: _Optional[_Iterable[_Union[FileMetadata, _Mapping]]] = ...) -> None: ...

class PersistArtifactsRequest(_message.Message):
    __slots__ = ("name", "paths", "session")
    NAME_FIELD_NUMBER: _ClassVar[int]
    PATHS_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    name: str
    paths: _containers.RepeatedScalarFieldContainer[str]
    session: _context_pb2.SessionContext
    def __init__(self, name: _Optional[str] = ..., paths: _Optional[_Iterable[str]] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class PersistArtifactsResponse(_message.Message):
    __slots__ = ("archive_path", "size_bytes", "sha256")
    ARCHIVE_PATH_FIELD_NUMBER: _ClassVar[int]
    SIZE_BYTES_FIELD_NUMBER: _ClassVar[int]
    SHA256_FIELD_NUMBER: _ClassVar[int]
    archive_path: str
    size_bytes: int
    sha256: str
    def __init__(self, archive_path: _Optional[str] = ..., size_bytes: _Optional[int] = ..., sha256: _Optional[str] = ...) -> None: ...

class RestoreArtifactsRequest(_message.Message):
    __slots__ = ("name", "destination", "session")
    NAME_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    name: str
    destination: str
    session: _context_pb2.SessionContext
    def __init__(self, name: _Optional[str] = ..., destination: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class RestoreArtifactsResponse(_message.Message):
    __slots__ = ("file_count",)
    FILE_COUNT_FIELD_NUMBER: _ClassVar[int]
    file_count: int
    def __init__(self, file_count: _Optional[int] = ...) -> None: ...

class ListStoredArtifactsRequest(_message.Message):
    __slots__ = ("session",)
    SESSION_FIELD_NUMBER: _ClassVar[int]
    session: _context_pb2.SessionContext
    def __init__(self, session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class StoredArtifact(_message.Message):
    __slots__ = ("name", "size_bytes", "created_at_unix_ms", "sha256")
    NAME_FIELD_NUMBER: _ClassVar[int]
    SIZE_BYTES_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_UNIX_MS_FIELD_NUMBER: _ClassVar[int]
    SHA256_FIELD_NUMBER: _ClassVar[int]
    name: str
    size_bytes: int
    created_at_unix_ms: int
    sha256: str
    def __init__(self, name: _Optional[str] = ..., size_bytes: _Optional[int] = ..., created_at_unix_ms: _Optional[int] = ..., sha256: _Optional[str] = ...) -> None: ...

class ListStoredArtifactsResponse(_message.Message):
    __slots__ = ("artifacts",)
    ARTIFACTS_FIELD_NUMBER: _ClassVar[int]
    artifacts: _containers.RepeatedCompositeFieldContainer[StoredArtifact]
    def __init__(self, artifacts: _Optional[_Iterable[_Union[StoredArtifact, _Mapping]]] = ...) -> None: ...
