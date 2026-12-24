from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class GetOrganizationLimitsRequest(_message.Message):
    __slots__ = ("organization_id",)
    ORGANIZATION_ID_FIELD_NUMBER: _ClassVar[int]
    organization_id: str
    def __init__(self, organization_id: _Optional[str] = ...) -> None: ...

class OrganizationLimits(_message.Message):
    __slots__ = ("organization_id", "max_sandboxes", "max_cpu_cores", "max_memory_mb", "max_requests_per_minute", "max_monthly_requests", "created_at", "updated_at", "max_concurrent_episodes", "max_creates_per_second", "max_queued_creates", "max_volumes", "max_storage_gb")
    ORGANIZATION_ID_FIELD_NUMBER: _ClassVar[int]
    MAX_SANDBOXES_FIELD_NUMBER: _ClassVar[int]
    MAX_CPU_CORES_FIELD_NUMBER: _ClassVar[int]
    MAX_MEMORY_MB_FIELD_NUMBER: _ClassVar[int]
    MAX_REQUESTS_PER_MINUTE_FIELD_NUMBER: _ClassVar[int]
    MAX_MONTHLY_REQUESTS_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    UPDATED_AT_FIELD_NUMBER: _ClassVar[int]
    MAX_CONCURRENT_EPISODES_FIELD_NUMBER: _ClassVar[int]
    MAX_CREATES_PER_SECOND_FIELD_NUMBER: _ClassVar[int]
    MAX_QUEUED_CREATES_FIELD_NUMBER: _ClassVar[int]
    MAX_VOLUMES_FIELD_NUMBER: _ClassVar[int]
    MAX_STORAGE_GB_FIELD_NUMBER: _ClassVar[int]
    organization_id: str
    max_sandboxes: int
    max_cpu_cores: int
    max_memory_mb: int
    max_requests_per_minute: int
    max_monthly_requests: int
    created_at: str
    updated_at: str
    max_concurrent_episodes: int
    max_creates_per_second: int
    max_queued_creates: int
    max_volumes: int
    max_storage_gb: int
    def __init__(self, organization_id: _Optional[str] = ..., max_sandboxes: _Optional[int] = ..., max_cpu_cores: _Optional[int] = ..., max_memory_mb: _Optional[int] = ..., max_requests_per_minute: _Optional[int] = ..., max_monthly_requests: _Optional[int] = ..., created_at: _Optional[str] = ..., updated_at: _Optional[str] = ..., max_concurrent_episodes: _Optional[int] = ..., max_creates_per_second: _Optional[int] = ..., max_queued_creates: _Optional[int] = ..., max_volumes: _Optional[int] = ..., max_storage_gb: _Optional[int] = ...) -> None: ...

class GetOrganizationLimitsResponse(_message.Message):
    __slots__ = ("limits",)
    LIMITS_FIELD_NUMBER: _ClassVar[int]
    limits: OrganizationLimits
    def __init__(self, limits: _Optional[_Union[OrganizationLimits, _Mapping]] = ...) -> None: ...

class UpdateOrganizationLimitsRequest(_message.Message):
    __slots__ = ("organization_id", "max_sandboxes", "clear_max_sandboxes", "max_cpu_cores", "clear_max_cpu_cores", "max_memory_mb", "clear_max_memory_mb", "max_requests_per_minute", "clear_max_requests_per_minute", "max_monthly_requests", "clear_max_monthly_requests", "max_concurrent_episodes", "clear_max_concurrent_episodes", "max_creates_per_second", "clear_max_creates_per_second", "max_queued_creates", "clear_max_queued_creates", "max_volumes", "clear_max_volumes", "max_storage_gb", "clear_max_storage_gb")
    ORGANIZATION_ID_FIELD_NUMBER: _ClassVar[int]
    MAX_SANDBOXES_FIELD_NUMBER: _ClassVar[int]
    CLEAR_MAX_SANDBOXES_FIELD_NUMBER: _ClassVar[int]
    MAX_CPU_CORES_FIELD_NUMBER: _ClassVar[int]
    CLEAR_MAX_CPU_CORES_FIELD_NUMBER: _ClassVar[int]
    MAX_MEMORY_MB_FIELD_NUMBER: _ClassVar[int]
    CLEAR_MAX_MEMORY_MB_FIELD_NUMBER: _ClassVar[int]
    MAX_REQUESTS_PER_MINUTE_FIELD_NUMBER: _ClassVar[int]
    CLEAR_MAX_REQUESTS_PER_MINUTE_FIELD_NUMBER: _ClassVar[int]
    MAX_MONTHLY_REQUESTS_FIELD_NUMBER: _ClassVar[int]
    CLEAR_MAX_MONTHLY_REQUESTS_FIELD_NUMBER: _ClassVar[int]
    MAX_CONCURRENT_EPISODES_FIELD_NUMBER: _ClassVar[int]
    CLEAR_MAX_CONCURRENT_EPISODES_FIELD_NUMBER: _ClassVar[int]
    MAX_CREATES_PER_SECOND_FIELD_NUMBER: _ClassVar[int]
    CLEAR_MAX_CREATES_PER_SECOND_FIELD_NUMBER: _ClassVar[int]
    MAX_QUEUED_CREATES_FIELD_NUMBER: _ClassVar[int]
    CLEAR_MAX_QUEUED_CREATES_FIELD_NUMBER: _ClassVar[int]
    MAX_VOLUMES_FIELD_NUMBER: _ClassVar[int]
    CLEAR_MAX_VOLUMES_FIELD_NUMBER: _ClassVar[int]
    MAX_STORAGE_GB_FIELD_NUMBER: _ClassVar[int]
    CLEAR_MAX_STORAGE_GB_FIELD_NUMBER: _ClassVar[int]
    organization_id: str
    max_sandboxes: int
    clear_max_sandboxes: bool
    max_cpu_cores: int
    clear_max_cpu_cores: bool
    max_memory_mb: int
    clear_max_memory_mb: bool
    max_requests_per_minute: int
    clear_max_requests_per_minute: bool
    max_monthly_requests: int
    clear_max_monthly_requests: bool
    max_concurrent_episodes: int
    clear_max_concurrent_episodes: bool
    max_creates_per_second: int
    clear_max_creates_per_second: bool
    max_queued_creates: int
    clear_max_queued_creates: bool
    max_volumes: int
    clear_max_volumes: bool
    max_storage_gb: int
    clear_max_storage_gb: bool
    def __init__(self, organization_id: _Optional[str] = ..., max_sandboxes: _Optional[int] = ..., clear_max_sandboxes: _Optional[bool] = ..., max_cpu_cores: _Optional[int] = ..., clear_max_cpu_cores: _Optional[bool] = ..., max_memory_mb: _Optional[int] = ..., clear_max_memory_mb: _Optional[bool] = ..., max_requests_per_minute: _Optional[int] = ..., clear_max_requests_per_minute: _Optional[bool] = ..., max_monthly_requests: _Optional[int] = ..., clear_max_monthly_requests: _Optional[bool] = ..., max_concurrent_episodes: _Optional[int] = ..., clear_max_concurrent_episodes: _Optional[bool] = ..., max_creates_per_second: _Optional[int] = ..., clear_max_creates_per_second: _Optional[bool] = ..., max_queued_creates: _Optional[int] = ..., clear_max_queued_creates: _Optional[bool] = ..., max_volumes: _Optional[int] = ..., clear_max_volumes: _Optional[bool] = ..., max_storage_gb: _Optional[int] = ..., clear_max_storage_gb: _Optional[bool] = ...) -> None: ...

class UpdateOrganizationLimitsResponse(_message.Message):
    __slots__ = ("limits",)
    LIMITS_FIELD_NUMBER: _ClassVar[int]
    limits: OrganizationLimits
    def __init__(self, limits: _Optional[_Union[OrganizationLimits, _Mapping]] = ...) -> None: ...
