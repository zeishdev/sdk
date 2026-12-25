from zeish.sandbox.policy.v1 import policy_pb2 as _policy_pb2
from zeish.sandbox.session.v1 import context_pb2 as _context_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class SandboxState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SANDBOX_STATE_UNSPECIFIED: _ClassVar[SandboxState]
    SANDBOX_STATE_CREATING: _ClassVar[SandboxState]
    SANDBOX_STATE_STARTING: _ClassVar[SandboxState]
    SANDBOX_STATE_RUNNING: _ClassVar[SandboxState]
    SANDBOX_STATE_PAUSING: _ClassVar[SandboxState]
    SANDBOX_STATE_PAUSED: _ClassVar[SandboxState]
    SANDBOX_STATE_RESUMING: _ClassVar[SandboxState]
    SANDBOX_STATE_STOPPING: _ClassVar[SandboxState]
    SANDBOX_STATE_STOPPED: _ClassVar[SandboxState]
    SANDBOX_STATE_FAILED: _ClassVar[SandboxState]
    SANDBOX_STATE_DESTROYING: _ClassVar[SandboxState]
    SANDBOX_STATE_DESTROYED: _ClassVar[SandboxState]
    SANDBOX_STATE_QUEUED: _ClassVar[SandboxState]

class SandboxDriver(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SANDBOX_DRIVER_UNSPECIFIED: _ClassVar[SandboxDriver]
    SANDBOX_DRIVER_FIRECRACKER: _ClassVar[SandboxDriver]
    SANDBOX_DRIVER_CLOUD_HYPERVISOR: _ClassVar[SandboxDriver]

class IngressProtocol(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    INGRESS_PROTOCOL_UNSPECIFIED: _ClassVar[IngressProtocol]
    INGRESS_PROTOCOL_TCP: _ClassVar[IngressProtocol]
    INGRESS_PROTOCOL_UDP: _ClassVar[IngressProtocol]

class IngressAccessPolicy(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    INGRESS_ACCESS_POLICY_UNSPECIFIED: _ClassVar[IngressAccessPolicy]
    INGRESS_ACCESS_POLICY_ORG: _ClassVar[IngressAccessPolicy]
    INGRESS_ACCESS_POLICY_PUBLIC: _ClassVar[IngressAccessPolicy]

class LogSortDirection(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    LOG_SORT_DIRECTION_UNSPECIFIED: _ClassVar[LogSortDirection]
    LOG_SORT_DIRECTION_DESCENDING: _ClassVar[LogSortDirection]
    LOG_SORT_DIRECTION_ASCENDING: _ClassVar[LogSortDirection]

class MetricSource(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    METRIC_SOURCE_UNSPECIFIED: _ClassVar[MetricSource]
    METRIC_SOURCE_GUEST: _ClassVar[MetricSource]
    METRIC_SOURCE_HOST: _ClassVar[MetricSource]
SANDBOX_STATE_UNSPECIFIED: SandboxState
SANDBOX_STATE_CREATING: SandboxState
SANDBOX_STATE_STARTING: SandboxState
SANDBOX_STATE_RUNNING: SandboxState
SANDBOX_STATE_PAUSING: SandboxState
SANDBOX_STATE_PAUSED: SandboxState
SANDBOX_STATE_RESUMING: SandboxState
SANDBOX_STATE_STOPPING: SandboxState
SANDBOX_STATE_STOPPED: SandboxState
SANDBOX_STATE_FAILED: SandboxState
SANDBOX_STATE_DESTROYING: SandboxState
SANDBOX_STATE_DESTROYED: SandboxState
SANDBOX_STATE_QUEUED: SandboxState
SANDBOX_DRIVER_UNSPECIFIED: SandboxDriver
SANDBOX_DRIVER_FIRECRACKER: SandboxDriver
SANDBOX_DRIVER_CLOUD_HYPERVISOR: SandboxDriver
INGRESS_PROTOCOL_UNSPECIFIED: IngressProtocol
INGRESS_PROTOCOL_TCP: IngressProtocol
INGRESS_PROTOCOL_UDP: IngressProtocol
INGRESS_ACCESS_POLICY_UNSPECIFIED: IngressAccessPolicy
INGRESS_ACCESS_POLICY_ORG: IngressAccessPolicy
INGRESS_ACCESS_POLICY_PUBLIC: IngressAccessPolicy
LOG_SORT_DIRECTION_UNSPECIFIED: LogSortDirection
LOG_SORT_DIRECTION_DESCENDING: LogSortDirection
LOG_SORT_DIRECTION_ASCENDING: LogSortDirection
METRIC_SOURCE_UNSPECIFIED: MetricSource
METRIC_SOURCE_GUEST: MetricSource
METRIC_SOURCE_HOST: MetricSource

class IngressExposure(_message.Message):
    __slots__ = ("mode", "protocol", "internal_port", "external_port", "access_policy")
    MODE_FIELD_NUMBER: _ClassVar[int]
    PROTOCOL_FIELD_NUMBER: _ClassVar[int]
    INTERNAL_PORT_FIELD_NUMBER: _ClassVar[int]
    EXTERNAL_PORT_FIELD_NUMBER: _ClassVar[int]
    ACCESS_POLICY_FIELD_NUMBER: _ClassVar[int]
    mode: str
    protocol: IngressProtocol
    internal_port: int
    external_port: int
    access_policy: IngressAccessPolicy
    def __init__(self, mode: _Optional[str] = ..., protocol: _Optional[_Union[IngressProtocol, str]] = ..., internal_port: _Optional[int] = ..., external_port: _Optional[int] = ..., access_policy: _Optional[_Union[IngressAccessPolicy, str]] = ...) -> None: ...

class VolumeRef(_message.Message):
    __slots__ = ("id", "name", "slug", "region", "size_gb", "mount_path")
    ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    SLUG_FIELD_NUMBER: _ClassVar[int]
    REGION_FIELD_NUMBER: _ClassVar[int]
    SIZE_GB_FIELD_NUMBER: _ClassVar[int]
    MOUNT_PATH_FIELD_NUMBER: _ClassVar[int]
    id: str
    name: str
    slug: str
    region: str
    size_gb: int
    mount_path: str
    def __init__(self, id: _Optional[str] = ..., name: _Optional[str] = ..., slug: _Optional[str] = ..., region: _Optional[str] = ..., size_gb: _Optional[int] = ..., mount_path: _Optional[str] = ...) -> None: ...

class MachineServicePort(_message.Message):
    __slots__ = ("port", "handlers")
    PORT_FIELD_NUMBER: _ClassVar[int]
    HANDLERS_FIELD_NUMBER: _ClassVar[int]
    port: int
    handlers: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, port: _Optional[int] = ..., handlers: _Optional[_Iterable[str]] = ...) -> None: ...

class MachineServiceEntry(_message.Message):
    __slots__ = ("name", "mode", "protocol", "internal_port", "ports", "url", "access_url", "access_token", "access_headers", "access_policy")
    class AccessHeadersEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    NAME_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    PROTOCOL_FIELD_NUMBER: _ClassVar[int]
    INTERNAL_PORT_FIELD_NUMBER: _ClassVar[int]
    PORTS_FIELD_NUMBER: _ClassVar[int]
    URL_FIELD_NUMBER: _ClassVar[int]
    ACCESS_URL_FIELD_NUMBER: _ClassVar[int]
    ACCESS_TOKEN_FIELD_NUMBER: _ClassVar[int]
    ACCESS_HEADERS_FIELD_NUMBER: _ClassVar[int]
    ACCESS_POLICY_FIELD_NUMBER: _ClassVar[int]
    name: str
    mode: str
    protocol: str
    internal_port: int
    ports: _containers.RepeatedCompositeFieldContainer[MachineServicePort]
    url: str
    access_url: str
    access_token: str
    access_headers: _containers.ScalarMap[str, str]
    access_policy: str
    def __init__(self, name: _Optional[str] = ..., mode: _Optional[str] = ..., protocol: _Optional[str] = ..., internal_port: _Optional[int] = ..., ports: _Optional[_Iterable[_Union[MachineServicePort, _Mapping]]] = ..., url: _Optional[str] = ..., access_url: _Optional[str] = ..., access_token: _Optional[str] = ..., access_headers: _Optional[_Mapping[str, str]] = ..., access_policy: _Optional[str] = ...) -> None: ...

class SandboxRuntime(_message.Message):
    __slots__ = ("id", "sandbox_id", "org_id", "provider", "provider_machine_id", "workflow_id", "state", "desired_state", "region", "dns_name", "services", "network_id", "volume_ids", "volumes", "instance_id", "last_sync_at", "last_error", "created_at", "updated_at", "deleted_at")
    ID_FIELD_NUMBER: _ClassVar[int]
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    ORG_ID_FIELD_NUMBER: _ClassVar[int]
    PROVIDER_FIELD_NUMBER: _ClassVar[int]
    PROVIDER_MACHINE_ID_FIELD_NUMBER: _ClassVar[int]
    WORKFLOW_ID_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    DESIRED_STATE_FIELD_NUMBER: _ClassVar[int]
    REGION_FIELD_NUMBER: _ClassVar[int]
    DNS_NAME_FIELD_NUMBER: _ClassVar[int]
    SERVICES_FIELD_NUMBER: _ClassVar[int]
    NETWORK_ID_FIELD_NUMBER: _ClassVar[int]
    VOLUME_IDS_FIELD_NUMBER: _ClassVar[int]
    VOLUMES_FIELD_NUMBER: _ClassVar[int]
    INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    LAST_SYNC_AT_FIELD_NUMBER: _ClassVar[int]
    LAST_ERROR_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    UPDATED_AT_FIELD_NUMBER: _ClassVar[int]
    DELETED_AT_FIELD_NUMBER: _ClassVar[int]
    id: str
    sandbox_id: str
    org_id: str
    provider: str
    provider_machine_id: str
    workflow_id: str
    state: str
    desired_state: str
    region: str
    dns_name: str
    services: _containers.RepeatedCompositeFieldContainer[MachineServiceEntry]
    network_id: str
    volume_ids: _containers.RepeatedScalarFieldContainer[str]
    volumes: _containers.RepeatedCompositeFieldContainer[VolumeRef]
    instance_id: str
    last_sync_at: str
    last_error: str
    created_at: str
    updated_at: str
    deleted_at: str
    def __init__(self, id: _Optional[str] = ..., sandbox_id: _Optional[str] = ..., org_id: _Optional[str] = ..., provider: _Optional[str] = ..., provider_machine_id: _Optional[str] = ..., workflow_id: _Optional[str] = ..., state: _Optional[str] = ..., desired_state: _Optional[str] = ..., region: _Optional[str] = ..., dns_name: _Optional[str] = ..., services: _Optional[_Iterable[_Union[MachineServiceEntry, _Mapping]]] = ..., network_id: _Optional[str] = ..., volume_ids: _Optional[_Iterable[str]] = ..., volumes: _Optional[_Iterable[_Union[VolumeRef, _Mapping]]] = ..., instance_id: _Optional[str] = ..., last_sync_at: _Optional[str] = ..., last_error: _Optional[str] = ..., created_at: _Optional[str] = ..., updated_at: _Optional[str] = ..., deleted_at: _Optional[str] = ...) -> None: ...

class SandboxDesktopState(_message.Message):
    __slots__ = ("available", "primary_display")
    AVAILABLE_FIELD_NUMBER: _ClassVar[int]
    PRIMARY_DISPLAY_FIELD_NUMBER: _ClassVar[int]
    available: bool
    primary_display: str
    def __init__(self, available: _Optional[bool] = ..., primary_display: _Optional[str] = ...) -> None: ...

class Sandbox(_message.Message):
    __slots__ = ("id", "organization_id", "name", "slug", "endpoint_name", "labels", "status", "desired_status", "status_raw", "desired_status_raw", "template_id", "driver", "region", "cpu_cores", "memory_mb", "ingress", "preview_url", "primary_dns_name", "last_error", "created_by_user_id", "created_at", "updated_at", "deleted_at", "runtime", "runtimes", "volumes", "desktop", "template_version_id", "shape_id", "workload_class", "network_policy_binding", "delete_volumes_on_delete", "admission", "idle_suspend_after_seconds", "guest_os")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    ORGANIZATION_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    SLUG_FIELD_NUMBER: _ClassVar[int]
    ENDPOINT_NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    DESIRED_STATUS_FIELD_NUMBER: _ClassVar[int]
    STATUS_RAW_FIELD_NUMBER: _ClassVar[int]
    DESIRED_STATUS_RAW_FIELD_NUMBER: _ClassVar[int]
    TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    DRIVER_FIELD_NUMBER: _ClassVar[int]
    REGION_FIELD_NUMBER: _ClassVar[int]
    CPU_CORES_FIELD_NUMBER: _ClassVar[int]
    MEMORY_MB_FIELD_NUMBER: _ClassVar[int]
    INGRESS_FIELD_NUMBER: _ClassVar[int]
    PREVIEW_URL_FIELD_NUMBER: _ClassVar[int]
    PRIMARY_DNS_NAME_FIELD_NUMBER: _ClassVar[int]
    LAST_ERROR_FIELD_NUMBER: _ClassVar[int]
    CREATED_BY_USER_ID_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    UPDATED_AT_FIELD_NUMBER: _ClassVar[int]
    DELETED_AT_FIELD_NUMBER: _ClassVar[int]
    RUNTIME_FIELD_NUMBER: _ClassVar[int]
    RUNTIMES_FIELD_NUMBER: _ClassVar[int]
    VOLUMES_FIELD_NUMBER: _ClassVar[int]
    DESKTOP_FIELD_NUMBER: _ClassVar[int]
    TEMPLATE_VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    SHAPE_ID_FIELD_NUMBER: _ClassVar[int]
    WORKLOAD_CLASS_FIELD_NUMBER: _ClassVar[int]
    NETWORK_POLICY_BINDING_FIELD_NUMBER: _ClassVar[int]
    DELETE_VOLUMES_ON_DELETE_FIELD_NUMBER: _ClassVar[int]
    ADMISSION_FIELD_NUMBER: _ClassVar[int]
    IDLE_SUSPEND_AFTER_SECONDS_FIELD_NUMBER: _ClassVar[int]
    GUEST_OS_FIELD_NUMBER: _ClassVar[int]
    id: str
    organization_id: str
    name: str
    slug: str
    endpoint_name: str
    labels: _containers.ScalarMap[str, str]
    status: SandboxState
    desired_status: SandboxState
    status_raw: str
    desired_status_raw: str
    template_id: str
    driver: SandboxDriver
    region: str
    cpu_cores: int
    memory_mb: int
    ingress: _containers.RepeatedCompositeFieldContainer[IngressExposure]
    preview_url: str
    primary_dns_name: str
    last_error: str
    created_by_user_id: str
    created_at: str
    updated_at: str
    deleted_at: str
    runtime: SandboxRuntime
    runtimes: _containers.RepeatedCompositeFieldContainer[SandboxRuntime]
    volumes: _containers.RepeatedCompositeFieldContainer[VolumeRef]
    desktop: SandboxDesktopState
    template_version_id: str
    shape_id: str
    workload_class: _policy_pb2.WorkloadClass
    network_policy_binding: _policy_pb2.NetworkPolicyBinding
    delete_volumes_on_delete: bool
    admission: SandboxAdmission
    idle_suspend_after_seconds: int
    guest_os: str
    def __init__(self, id: _Optional[str] = ..., organization_id: _Optional[str] = ..., name: _Optional[str] = ..., slug: _Optional[str] = ..., endpoint_name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., status: _Optional[_Union[SandboxState, str]] = ..., desired_status: _Optional[_Union[SandboxState, str]] = ..., status_raw: _Optional[str] = ..., desired_status_raw: _Optional[str] = ..., template_id: _Optional[str] = ..., driver: _Optional[_Union[SandboxDriver, str]] = ..., region: _Optional[str] = ..., cpu_cores: _Optional[int] = ..., memory_mb: _Optional[int] = ..., ingress: _Optional[_Iterable[_Union[IngressExposure, _Mapping]]] = ..., preview_url: _Optional[str] = ..., primary_dns_name: _Optional[str] = ..., last_error: _Optional[str] = ..., created_by_user_id: _Optional[str] = ..., created_at: _Optional[str] = ..., updated_at: _Optional[str] = ..., deleted_at: _Optional[str] = ..., runtime: _Optional[_Union[SandboxRuntime, _Mapping]] = ..., runtimes: _Optional[_Iterable[_Union[SandboxRuntime, _Mapping]]] = ..., volumes: _Optional[_Iterable[_Union[VolumeRef, _Mapping]]] = ..., desktop: _Optional[_Union[SandboxDesktopState, _Mapping]] = ..., template_version_id: _Optional[str] = ..., shape_id: _Optional[str] = ..., workload_class: _Optional[_Union[_policy_pb2.WorkloadClass, str]] = ..., network_policy_binding: _Optional[_Union[_policy_pb2.NetworkPolicyBinding, _Mapping]] = ..., delete_volumes_on_delete: _Optional[bool] = ..., admission: _Optional[_Union[SandboxAdmission, _Mapping]] = ..., idle_suspend_after_seconds: _Optional[int] = ..., guest_os: _Optional[str] = ...) -> None: ...

class SecretReference(_message.Message):
    __slots__ = ("secret_id", "target", "target_name")
    SECRET_ID_FIELD_NUMBER: _ClassVar[int]
    TARGET_FIELD_NUMBER: _ClassVar[int]
    TARGET_NAME_FIELD_NUMBER: _ClassVar[int]
    secret_id: str
    target: str
    target_name: str
    def __init__(self, secret_id: _Optional[str] = ..., target: _Optional[str] = ..., target_name: _Optional[str] = ...) -> None: ...

class SecretInjection(_message.Message):
    __slots__ = ("refs", "mode")
    REFS_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    refs: _containers.RepeatedCompositeFieldContainer[SecretReference]
    mode: str
    def __init__(self, refs: _Optional[_Iterable[_Union[SecretReference, _Mapping]]] = ..., mode: _Optional[str] = ...) -> None: ...

class CreateSandboxVolume(_message.Message):
    __slots__ = ("name", "slug", "region", "size_gb")
    NAME_FIELD_NUMBER: _ClassVar[int]
    SLUG_FIELD_NUMBER: _ClassVar[int]
    REGION_FIELD_NUMBER: _ClassVar[int]
    SIZE_GB_FIELD_NUMBER: _ClassVar[int]
    name: str
    slug: str
    region: str
    size_gb: int
    def __init__(self, name: _Optional[str] = ..., slug: _Optional[str] = ..., region: _Optional[str] = ..., size_gb: _Optional[int] = ...) -> None: ...

class SandboxAdmission(_message.Message):
    __slots__ = ("queue_position", "estimated_start_at")
    QUEUE_POSITION_FIELD_NUMBER: _ClassVar[int]
    ESTIMATED_START_AT_FIELD_NUMBER: _ClassVar[int]
    queue_position: int
    estimated_start_at: str
    def __init__(self, queue_position: _Optional[int] = ..., estimated_start_at: _Optional[str] = ...) -> None: ...

class CreateSandboxRequest(_message.Message):
    __slots__ = ("name", "endpoint_name", "driver", "template_id", "region", "cpu", "memory", "network_id", "volume_ids", "create_volumes", "labels", "ingress", "secret_injection", "template_version_id", "shape_id", "session", "delete_volumes_on_delete", "ephemeral", "ttl_seconds", "idle_suspend_after_seconds", "allow_queue", "source", "count")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    NAME_FIELD_NUMBER: _ClassVar[int]
    ENDPOINT_NAME_FIELD_NUMBER: _ClassVar[int]
    DRIVER_FIELD_NUMBER: _ClassVar[int]
    TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    REGION_FIELD_NUMBER: _ClassVar[int]
    CPU_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    NETWORK_ID_FIELD_NUMBER: _ClassVar[int]
    VOLUME_IDS_FIELD_NUMBER: _ClassVar[int]
    CREATE_VOLUMES_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    INGRESS_FIELD_NUMBER: _ClassVar[int]
    SECRET_INJECTION_FIELD_NUMBER: _ClassVar[int]
    TEMPLATE_VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    SHAPE_ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    DELETE_VOLUMES_ON_DELETE_FIELD_NUMBER: _ClassVar[int]
    EPHEMERAL_FIELD_NUMBER: _ClassVar[int]
    TTL_SECONDS_FIELD_NUMBER: _ClassVar[int]
    IDLE_SUSPEND_AFTER_SECONDS_FIELD_NUMBER: _ClassVar[int]
    ALLOW_QUEUE_FIELD_NUMBER: _ClassVar[int]
    SOURCE_FIELD_NUMBER: _ClassVar[int]
    COUNT_FIELD_NUMBER: _ClassVar[int]
    name: str
    endpoint_name: str
    driver: SandboxDriver
    template_id: str
    region: str
    cpu: int
    memory: int
    network_id: str
    volume_ids: _containers.RepeatedScalarFieldContainer[str]
    create_volumes: _containers.RepeatedCompositeFieldContainer[CreateSandboxVolume]
    labels: _containers.ScalarMap[str, str]
    ingress: _containers.RepeatedCompositeFieldContainer[IngressExposure]
    secret_injection: SecretInjection
    template_version_id: str
    shape_id: str
    session: _context_pb2.SessionContext
    delete_volumes_on_delete: bool
    ephemeral: bool
    ttl_seconds: int
    idle_suspend_after_seconds: int
    allow_queue: bool
    source: CreateSandboxSource
    count: int
    def __init__(self, name: _Optional[str] = ..., endpoint_name: _Optional[str] = ..., driver: _Optional[_Union[SandboxDriver, str]] = ..., template_id: _Optional[str] = ..., region: _Optional[str] = ..., cpu: _Optional[int] = ..., memory: _Optional[int] = ..., network_id: _Optional[str] = ..., volume_ids: _Optional[_Iterable[str]] = ..., create_volumes: _Optional[_Iterable[_Union[CreateSandboxVolume, _Mapping]]] = ..., labels: _Optional[_Mapping[str, str]] = ..., ingress: _Optional[_Iterable[_Union[IngressExposure, _Mapping]]] = ..., secret_injection: _Optional[_Union[SecretInjection, _Mapping]] = ..., template_version_id: _Optional[str] = ..., shape_id: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ..., delete_volumes_on_delete: _Optional[bool] = ..., ephemeral: _Optional[bool] = ..., ttl_seconds: _Optional[int] = ..., idle_suspend_after_seconds: _Optional[int] = ..., allow_queue: _Optional[bool] = ..., source: _Optional[_Union[CreateSandboxSource, _Mapping]] = ..., count: _Optional[int] = ...) -> None: ...

class CreateSandboxSource(_message.Message):
    __slots__ = ("template_id", "snapshot_id")
    TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    SNAPSHOT_ID_FIELD_NUMBER: _ClassVar[int]
    template_id: str
    snapshot_id: str
    def __init__(self, template_id: _Optional[str] = ..., snapshot_id: _Optional[str] = ...) -> None: ...

class CreateSandboxResponse(_message.Message):
    __slots__ = ("sandbox", "sandboxes", "group_id")
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    SANDBOXES_FIELD_NUMBER: _ClassVar[int]
    GROUP_ID_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    sandboxes: _containers.RepeatedCompositeFieldContainer[Sandbox]
    group_id: str
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ..., sandboxes: _Optional[_Iterable[_Union[Sandbox, _Mapping]]] = ..., group_id: _Optional[str] = ...) -> None: ...

class GetSandboxRequest(_message.Message):
    __slots__ = ("id",)
    ID_FIELD_NUMBER: _ClassVar[int]
    id: str
    def __init__(self, id: _Optional[str] = ...) -> None: ...

class GetSandboxResponse(_message.Message):
    __slots__ = ("sandbox",)
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class ListSandboxesRequest(_message.Message):
    __slots__ = ("limit", "cursor")
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    CURSOR_FIELD_NUMBER: _ClassVar[int]
    limit: int
    cursor: str
    def __init__(self, limit: _Optional[int] = ..., cursor: _Optional[str] = ...) -> None: ...

class ListSandboxesResponse(_message.Message):
    __slots__ = ("sandboxes", "next_cursor")
    SANDBOXES_FIELD_NUMBER: _ClassVar[int]
    NEXT_CURSOR_FIELD_NUMBER: _ClassVar[int]
    sandboxes: _containers.RepeatedCompositeFieldContainer[Sandbox]
    next_cursor: str
    def __init__(self, sandboxes: _Optional[_Iterable[_Union[Sandbox, _Mapping]]] = ..., next_cursor: _Optional[str] = ...) -> None: ...

class UpdateSandboxRequest(_message.Message):
    __slots__ = ("id", "name", "template_id", "region", "cpu", "memory", "network_id", "clear_network_id", "volume_ids", "set_volume_ids", "labels", "set_labels", "session", "allow_machine_replacement")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    REGION_FIELD_NUMBER: _ClassVar[int]
    CPU_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    NETWORK_ID_FIELD_NUMBER: _ClassVar[int]
    CLEAR_NETWORK_ID_FIELD_NUMBER: _ClassVar[int]
    VOLUME_IDS_FIELD_NUMBER: _ClassVar[int]
    SET_VOLUME_IDS_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    SET_LABELS_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    ALLOW_MACHINE_REPLACEMENT_FIELD_NUMBER: _ClassVar[int]
    id: str
    name: str
    template_id: str
    region: str
    cpu: int
    memory: int
    network_id: str
    clear_network_id: bool
    volume_ids: _containers.RepeatedScalarFieldContainer[str]
    set_volume_ids: bool
    labels: _containers.ScalarMap[str, str]
    set_labels: bool
    session: _context_pb2.SessionContext
    allow_machine_replacement: bool
    def __init__(self, id: _Optional[str] = ..., name: _Optional[str] = ..., template_id: _Optional[str] = ..., region: _Optional[str] = ..., cpu: _Optional[int] = ..., memory: _Optional[int] = ..., network_id: _Optional[str] = ..., clear_network_id: _Optional[bool] = ..., volume_ids: _Optional[_Iterable[str]] = ..., set_volume_ids: _Optional[bool] = ..., labels: _Optional[_Mapping[str, str]] = ..., set_labels: _Optional[bool] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ..., allow_machine_replacement: _Optional[bool] = ...) -> None: ...

class UpdateSandboxResponse(_message.Message):
    __slots__ = ("sandbox",)
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class DeleteSandboxRequest(_message.Message):
    __slots__ = ("id", "session")
    ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    id: str
    session: _context_pb2.SessionContext
    def __init__(self, id: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class DeleteSandboxResponse(_message.Message):
    __slots__ = ("sandbox",)
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class CloneSandboxRequest(_message.Message):
    __slots__ = ("id", "name", "restore_successor_approval_id", "session")
    ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    RESTORE_SUCCESSOR_APPROVAL_ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    id: str
    name: str
    restore_successor_approval_id: str
    session: _context_pb2.SessionContext
    def __init__(self, id: _Optional[str] = ..., name: _Optional[str] = ..., restore_successor_approval_id: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class CloneSandboxResponse(_message.Message):
    __slots__ = ("sandbox",)
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class SyncSshKeysRequest(_message.Message):
    __slots__ = ("id", "session")
    ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    id: str
    session: _context_pb2.SessionContext
    def __init__(self, id: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class SyncSshKeysResponse(_message.Message):
    __slots__ = ("sandbox",)
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class StartSandboxRequest(_message.Message):
    __slots__ = ("id", "session")
    ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    id: str
    session: _context_pb2.SessionContext
    def __init__(self, id: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class StartSandboxResponse(_message.Message):
    __slots__ = ("sandbox",)
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class PauseSandboxRequest(_message.Message):
    __slots__ = ("id", "session")
    ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    id: str
    session: _context_pb2.SessionContext
    def __init__(self, id: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class PauseSandboxResponse(_message.Message):
    __slots__ = ("sandbox",)
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class ResumeSandboxRequest(_message.Message):
    __slots__ = ("id", "session")
    ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    id: str
    session: _context_pb2.SessionContext
    def __init__(self, id: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class ResumeSandboxResponse(_message.Message):
    __slots__ = ("sandbox",)
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class StopSandboxRequest(_message.Message):
    __slots__ = ("id", "session")
    ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    id: str
    session: _context_pb2.SessionContext
    def __init__(self, id: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class StopSandboxResponse(_message.Message):
    __slots__ = ("sandbox",)
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class KillSandboxRequest(_message.Message):
    __slots__ = ("id", "session")
    ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    id: str
    session: _context_pb2.SessionContext
    def __init__(self, id: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class KillSandboxResponse(_message.Message):
    __slots__ = ("sandbox",)
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class GetSandboxAccessRequest(_message.Message):
    __slots__ = ("id", "wait_seconds")
    ID_FIELD_NUMBER: _ClassVar[int]
    WAIT_SECONDS_FIELD_NUMBER: _ClassVar[int]
    id: str
    wait_seconds: int
    def __init__(self, id: _Optional[str] = ..., wait_seconds: _Optional[int] = ...) -> None: ...

class GetSandboxAccessResponse(_message.Message):
    __slots__ = ("sandbox_rpc_url", "token", "expires_at", "sandbox")
    SANDBOX_RPC_URL_FIELD_NUMBER: _ClassVar[int]
    TOKEN_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox_rpc_url: str
    token: str
    expires_at: str
    sandbox: Sandbox
    def __init__(self, sandbox_rpc_url: _Optional[str] = ..., token: _Optional[str] = ..., expires_at: _Optional[str] = ..., sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class GetTerminalUrlRequest(_message.Message):
    __slots__ = ("id",)
    ID_FIELD_NUMBER: _ClassVar[int]
    id: str
    def __init__(self, id: _Optional[str] = ...) -> None: ...

class GetTerminalUrlResponse(_message.Message):
    __slots__ = ("url",)
    URL_FIELD_NUMBER: _ClassVar[int]
    url: str
    def __init__(self, url: _Optional[str] = ...) -> None: ...

class CreatePreviewCodeRequest(_message.Message):
    __slots__ = ("id", "port", "path", "ttl_seconds")
    ID_FIELD_NUMBER: _ClassVar[int]
    PORT_FIELD_NUMBER: _ClassVar[int]
    PATH_FIELD_NUMBER: _ClassVar[int]
    TTL_SECONDS_FIELD_NUMBER: _ClassVar[int]
    id: str
    port: int
    path: str
    ttl_seconds: int
    def __init__(self, id: _Optional[str] = ..., port: _Optional[int] = ..., path: _Optional[str] = ..., ttl_seconds: _Optional[int] = ...) -> None: ...

class CreatePreviewCodeResponse(_message.Message):
    __slots__ = ("url", "handoff_url", "base_url", "code", "expires_at")
    URL_FIELD_NUMBER: _ClassVar[int]
    HANDOFF_URL_FIELD_NUMBER: _ClassVar[int]
    BASE_URL_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    url: str
    handoff_url: str
    base_url: str
    code: str
    expires_at: str
    def __init__(self, url: _Optional[str] = ..., handoff_url: _Optional[str] = ..., base_url: _Optional[str] = ..., code: _Optional[str] = ..., expires_at: _Optional[str] = ...) -> None: ...

class CreateTunnelAccessRequest(_message.Message):
    __slots__ = ("id", "ttl_seconds")
    ID_FIELD_NUMBER: _ClassVar[int]
    TTL_SECONDS_FIELD_NUMBER: _ClassVar[int]
    id: str
    ttl_seconds: int
    def __init__(self, id: _Optional[str] = ..., ttl_seconds: _Optional[int] = ...) -> None: ...

class CreateTunnelAccessResponse(_message.Message):
    __slots__ = ("ws_url", "token", "expires_at")
    WS_URL_FIELD_NUMBER: _ClassVar[int]
    TOKEN_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    ws_url: str
    token: str
    expires_at: str
    def __init__(self, ws_url: _Optional[str] = ..., token: _Optional[str] = ..., expires_at: _Optional[str] = ...) -> None: ...

class CreateDesktopAccessRequest(_message.Message):
    __slots__ = ("id", "display")
    ID_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    id: str
    display: str
    def __init__(self, id: _Optional[str] = ..., display: _Optional[str] = ...) -> None: ...

class CreateDesktopAccessResponse(_message.Message):
    __slots__ = ("token", "expires_at", "desktop_rpc_url", "vnc_url", "cdp_url", "display")
    TOKEN_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    DESKTOP_RPC_URL_FIELD_NUMBER: _ClassVar[int]
    VNC_URL_FIELD_NUMBER: _ClassVar[int]
    CDP_URL_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    token: str
    expires_at: str
    desktop_rpc_url: str
    vnc_url: str
    cdp_url: str
    display: str
    def __init__(self, token: _Optional[str] = ..., expires_at: _Optional[str] = ..., desktop_rpc_url: _Optional[str] = ..., vnc_url: _Optional[str] = ..., cdp_url: _Optional[str] = ..., display: _Optional[str] = ...) -> None: ...

class OpenDesktopForkRequest(_message.Message):
    __slots__ = ("id", "owner_token", "viewport_width", "viewport_height")
    ID_FIELD_NUMBER: _ClassVar[int]
    OWNER_TOKEN_FIELD_NUMBER: _ClassVar[int]
    VIEWPORT_WIDTH_FIELD_NUMBER: _ClassVar[int]
    VIEWPORT_HEIGHT_FIELD_NUMBER: _ClassVar[int]
    id: str
    owner_token: str
    viewport_width: int
    viewport_height: int
    def __init__(self, id: _Optional[str] = ..., owner_token: _Optional[str] = ..., viewport_width: _Optional[int] = ..., viewport_height: _Optional[int] = ...) -> None: ...

class OpenDesktopForkResponse(_message.Message):
    __slots__ = ("token", "expires_at", "desktop_rpc_url", "desktop_session_base_url", "scope", "owner_token", "hint")
    TOKEN_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    DESKTOP_RPC_URL_FIELD_NUMBER: _ClassVar[int]
    DESKTOP_SESSION_BASE_URL_FIELD_NUMBER: _ClassVar[int]
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    OWNER_TOKEN_FIELD_NUMBER: _ClassVar[int]
    HINT_FIELD_NUMBER: _ClassVar[int]
    token: str
    expires_at: str
    desktop_rpc_url: str
    desktop_session_base_url: str
    scope: str
    owner_token: str
    hint: str
    def __init__(self, token: _Optional[str] = ..., expires_at: _Optional[str] = ..., desktop_rpc_url: _Optional[str] = ..., desktop_session_base_url: _Optional[str] = ..., scope: _Optional[str] = ..., owner_token: _Optional[str] = ..., hint: _Optional[str] = ...) -> None: ...

class CloseDesktopForkRequest(_message.Message):
    __slots__ = ("id", "display", "owner_token")
    ID_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    OWNER_TOKEN_FIELD_NUMBER: _ClassVar[int]
    id: str
    display: str
    owner_token: str
    def __init__(self, id: _Optional[str] = ..., display: _Optional[str] = ..., owner_token: _Optional[str] = ...) -> None: ...

class CloseDesktopForkResponse(_message.Message):
    __slots__ = ("token", "expires_at", "desktop_rpc_url", "desktop_session_base_url", "scope", "owner_token", "hint", "display")
    TOKEN_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    DESKTOP_RPC_URL_FIELD_NUMBER: _ClassVar[int]
    DESKTOP_SESSION_BASE_URL_FIELD_NUMBER: _ClassVar[int]
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    OWNER_TOKEN_FIELD_NUMBER: _ClassVar[int]
    HINT_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_FIELD_NUMBER: _ClassVar[int]
    token: str
    expires_at: str
    desktop_rpc_url: str
    desktop_session_base_url: str
    scope: str
    owner_token: str
    hint: str
    display: str
    def __init__(self, token: _Optional[str] = ..., expires_at: _Optional[str] = ..., desktop_rpc_url: _Optional[str] = ..., desktop_session_base_url: _Optional[str] = ..., scope: _Optional[str] = ..., owner_token: _Optional[str] = ..., hint: _Optional[str] = ..., display: _Optional[str] = ...) -> None: ...

class AddPortRequest(_message.Message):
    __slots__ = ("id", "internal_port", "external_port", "protocol", "access_policy", "session")
    ID_FIELD_NUMBER: _ClassVar[int]
    INTERNAL_PORT_FIELD_NUMBER: _ClassVar[int]
    EXTERNAL_PORT_FIELD_NUMBER: _ClassVar[int]
    PROTOCOL_FIELD_NUMBER: _ClassVar[int]
    ACCESS_POLICY_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    id: str
    internal_port: int
    external_port: int
    protocol: IngressProtocol
    access_policy: IngressAccessPolicy
    session: _context_pb2.SessionContext
    def __init__(self, id: _Optional[str] = ..., internal_port: _Optional[int] = ..., external_port: _Optional[int] = ..., protocol: _Optional[_Union[IngressProtocol, str]] = ..., access_policy: _Optional[_Union[IngressAccessPolicy, str]] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class AddPortResponse(_message.Message):
    __slots__ = ("sandbox",)
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class SharePortRequest(_message.Message):
    __slots__ = ("id", "port", "policy", "session")
    ID_FIELD_NUMBER: _ClassVar[int]
    PORT_FIELD_NUMBER: _ClassVar[int]
    POLICY_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    id: str
    port: int
    policy: str
    session: _context_pb2.SessionContext
    def __init__(self, id: _Optional[str] = ..., port: _Optional[int] = ..., policy: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class SharePortResponse(_message.Message):
    __slots__ = ("sandbox",)
    SANDBOX_FIELD_NUMBER: _ClassVar[int]
    sandbox: Sandbox
    def __init__(self, sandbox: _Optional[_Union[Sandbox, _Mapping]] = ...) -> None: ...

class Snapshot(_message.Message):
    __slots__ = ("id", "sandbox_id", "display_name", "status", "created_at", "base_version_id", "cpu_cores", "memory_mb", "size_bytes", "last_error")
    ID_FIELD_NUMBER: _ClassVar[int]
    SANDBOX_ID_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_NAME_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    BASE_VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    CPU_CORES_FIELD_NUMBER: _ClassVar[int]
    MEMORY_MB_FIELD_NUMBER: _ClassVar[int]
    SIZE_BYTES_FIELD_NUMBER: _ClassVar[int]
    LAST_ERROR_FIELD_NUMBER: _ClassVar[int]
    id: str
    sandbox_id: str
    display_name: str
    status: str
    created_at: str
    base_version_id: str
    cpu_cores: int
    memory_mb: int
    size_bytes: int
    last_error: str
    def __init__(self, id: _Optional[str] = ..., sandbox_id: _Optional[str] = ..., display_name: _Optional[str] = ..., status: _Optional[str] = ..., created_at: _Optional[str] = ..., base_version_id: _Optional[str] = ..., cpu_cores: _Optional[int] = ..., memory_mb: _Optional[int] = ..., size_bytes: _Optional[int] = ..., last_error: _Optional[str] = ...) -> None: ...

class CreateSnapshotRequest(_message.Message):
    __slots__ = ("id", "display_name", "session")
    ID_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_NAME_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    id: str
    display_name: str
    session: _context_pb2.SessionContext
    def __init__(self, id: _Optional[str] = ..., display_name: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class CreateSnapshotResponse(_message.Message):
    __slots__ = ("snapshot",)
    SNAPSHOT_FIELD_NUMBER: _ClassVar[int]
    snapshot: Snapshot
    def __init__(self, snapshot: _Optional[_Union[Snapshot, _Mapping]] = ...) -> None: ...

class ListSnapshotsRequest(_message.Message):
    __slots__ = ("id",)
    ID_FIELD_NUMBER: _ClassVar[int]
    id: str
    def __init__(self, id: _Optional[str] = ...) -> None: ...

class ListSnapshotsResponse(_message.Message):
    __slots__ = ("snapshots",)
    SNAPSHOTS_FIELD_NUMBER: _ClassVar[int]
    snapshots: _containers.RepeatedCompositeFieldContainer[Snapshot]
    def __init__(self, snapshots: _Optional[_Iterable[_Union[Snapshot, _Mapping]]] = ...) -> None: ...

class DeleteSnapshotRequest(_message.Message):
    __slots__ = ("id", "snapshot_id", "session")
    ID_FIELD_NUMBER: _ClassVar[int]
    SNAPSHOT_ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    id: str
    snapshot_id: str
    session: _context_pb2.SessionContext
    def __init__(self, id: _Optional[str] = ..., snapshot_id: _Optional[str] = ..., session: _Optional[_Union[_context_pb2.SessionContext, _Mapping]] = ...) -> None: ...

class DeleteSnapshotResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class ListLogsRequest(_message.Message):
    __slots__ = ("id", "limit", "service", "source")
    ID_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    SERVICE_FIELD_NUMBER: _ClassVar[int]
    SOURCE_FIELD_NUMBER: _ClassVar[int]
    id: str
    limit: int
    service: str
    source: str
    def __init__(self, id: _Optional[str] = ..., limit: _Optional[int] = ..., service: _Optional[str] = ..., source: _Optional[str] = ...) -> None: ...

class LogEntry(_message.Message):
    __slots__ = ("timestamp", "service", "message")
    TIMESTAMP_FIELD_NUMBER: _ClassVar[int]
    SERVICE_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    timestamp: str
    service: str
    message: str
    def __init__(self, timestamp: _Optional[str] = ..., service: _Optional[str] = ..., message: _Optional[str] = ...) -> None: ...

class ListLogsResponse(_message.Message):
    __slots__ = ("entries",)
    ENTRIES_FIELD_NUMBER: _ClassVar[int]
    entries: _containers.RepeatedCompositeFieldContainer[LogEntry]
    def __init__(self, entries: _Optional[_Iterable[_Union[LogEntry, _Mapping]]] = ...) -> None: ...

class QueryLogsRequest(_message.Message):
    __slots__ = ("id", "start", "end", "query", "limit", "direction", "cursor", "histogram_buckets")
    ID_FIELD_NUMBER: _ClassVar[int]
    START_FIELD_NUMBER: _ClassVar[int]
    END_FIELD_NUMBER: _ClassVar[int]
    QUERY_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    DIRECTION_FIELD_NUMBER: _ClassVar[int]
    CURSOR_FIELD_NUMBER: _ClassVar[int]
    HISTOGRAM_BUCKETS_FIELD_NUMBER: _ClassVar[int]
    id: str
    start: str
    end: str
    query: str
    limit: int
    direction: LogSortDirection
    cursor: str
    histogram_buckets: int
    def __init__(self, id: _Optional[str] = ..., start: _Optional[str] = ..., end: _Optional[str] = ..., query: _Optional[str] = ..., limit: _Optional[int] = ..., direction: _Optional[_Union[LogSortDirection, str]] = ..., cursor: _Optional[str] = ..., histogram_buckets: _Optional[int] = ...) -> None: ...

class LogRecord(_message.Message):
    __slots__ = ("id", "timestamp", "source", "stream", "level", "message", "machine_id", "attributes")
    class AttributesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    TIMESTAMP_FIELD_NUMBER: _ClassVar[int]
    SOURCE_FIELD_NUMBER: _ClassVar[int]
    STREAM_FIELD_NUMBER: _ClassVar[int]
    LEVEL_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    MACHINE_ID_FIELD_NUMBER: _ClassVar[int]
    ATTRIBUTES_FIELD_NUMBER: _ClassVar[int]
    id: str
    timestamp: str
    source: str
    stream: str
    level: str
    message: str
    machine_id: str
    attributes: _containers.ScalarMap[str, str]
    def __init__(self, id: _Optional[str] = ..., timestamp: _Optional[str] = ..., source: _Optional[str] = ..., stream: _Optional[str] = ..., level: _Optional[str] = ..., message: _Optional[str] = ..., machine_id: _Optional[str] = ..., attributes: _Optional[_Mapping[str, str]] = ...) -> None: ...

class LogFacetValue(_message.Message):
    __slots__ = ("value", "count")
    VALUE_FIELD_NUMBER: _ClassVar[int]
    COUNT_FIELD_NUMBER: _ClassVar[int]
    value: str
    count: int
    def __init__(self, value: _Optional[str] = ..., count: _Optional[int] = ...) -> None: ...

class LogFacet(_message.Message):
    __slots__ = ("name", "values")
    NAME_FIELD_NUMBER: _ClassVar[int]
    VALUES_FIELD_NUMBER: _ClassVar[int]
    name: str
    values: _containers.RepeatedCompositeFieldContainer[LogFacetValue]
    def __init__(self, name: _Optional[str] = ..., values: _Optional[_Iterable[_Union[LogFacetValue, _Mapping]]] = ...) -> None: ...

class LogHistogramBucket(_message.Message):
    __slots__ = ("start", "counts")
    class CountsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: int
        def __init__(self, key: _Optional[str] = ..., value: _Optional[int] = ...) -> None: ...
    START_FIELD_NUMBER: _ClassVar[int]
    COUNTS_FIELD_NUMBER: _ClassVar[int]
    start: str
    counts: _containers.ScalarMap[str, int]
    def __init__(self, start: _Optional[str] = ..., counts: _Optional[_Mapping[str, int]] = ...) -> None: ...

class QueryLogsResponse(_message.Message):
    __slots__ = ("records", "next_cursor", "histogram", "facets", "backend", "start", "end")
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    NEXT_CURSOR_FIELD_NUMBER: _ClassVar[int]
    HISTOGRAM_FIELD_NUMBER: _ClassVar[int]
    FACETS_FIELD_NUMBER: _ClassVar[int]
    BACKEND_FIELD_NUMBER: _ClassVar[int]
    START_FIELD_NUMBER: _ClassVar[int]
    END_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[LogRecord]
    next_cursor: str
    histogram: _containers.RepeatedCompositeFieldContainer[LogHistogramBucket]
    facets: _containers.RepeatedCompositeFieldContainer[LogFacet]
    backend: str
    start: str
    end: str
    def __init__(self, records: _Optional[_Iterable[_Union[LogRecord, _Mapping]]] = ..., next_cursor: _Optional[str] = ..., histogram: _Optional[_Iterable[_Union[LogHistogramBucket, _Mapping]]] = ..., facets: _Optional[_Iterable[_Union[LogFacet, _Mapping]]] = ..., backend: _Optional[str] = ..., start: _Optional[str] = ..., end: _Optional[str] = ...) -> None: ...

class ListEventsRequest(_message.Message):
    __slots__ = ("id", "limit")
    ID_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    id: str
    limit: int
    def __init__(self, id: _Optional[str] = ..., limit: _Optional[int] = ...) -> None: ...

class SandboxEvent(_message.Message):
    __slots__ = ("id", "type", "status", "source", "timestamp", "message")
    ID_FIELD_NUMBER: _ClassVar[int]
    TYPE_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    SOURCE_FIELD_NUMBER: _ClassVar[int]
    TIMESTAMP_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    id: str
    type: str
    status: str
    source: str
    timestamp: str
    message: str
    def __init__(self, id: _Optional[str] = ..., type: _Optional[str] = ..., status: _Optional[str] = ..., source: _Optional[str] = ..., timestamp: _Optional[str] = ..., message: _Optional[str] = ...) -> None: ...

class ListEventsResponse(_message.Message):
    __slots__ = ("events",)
    EVENTS_FIELD_NUMBER: _ClassVar[int]
    events: _containers.RepeatedCompositeFieldContainer[SandboxEvent]
    def __init__(self, events: _Optional[_Iterable[_Union[SandboxEvent, _Mapping]]] = ...) -> None: ...

class GetMetricsRequest(_message.Message):
    __slots__ = ("id", "to", "step")
    ID_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    STEP_FIELD_NUMBER: _ClassVar[int]
    id: str
    to: str
    step: str
    def __init__(self, id: _Optional[str] = ..., to: _Optional[str] = ..., step: _Optional[str] = ..., **kwargs) -> None: ...

class GetMetricsResponse(_message.Message):
    __slots__ = ("metrics_json",)
    METRICS_JSON_FIELD_NUMBER: _ClassVar[int]
    metrics_json: str
    def __init__(self, metrics_json: _Optional[str] = ...) -> None: ...

class GetLiveMetricsRequest(_message.Message):
    __slots__ = ("id",)
    ID_FIELD_NUMBER: _ClassVar[int]
    id: str
    def __init__(self, id: _Optional[str] = ...) -> None: ...

class GetLiveMetricsResponse(_message.Message):
    __slots__ = ("metrics",)
    METRICS_FIELD_NUMBER: _ClassVar[int]
    metrics: LiveMetrics
    def __init__(self, metrics: _Optional[_Union[LiveMetrics, _Mapping]] = ...) -> None: ...

class ListLiveMetricsRequest(_message.Message):
    __slots__ = ("ids",)
    IDS_FIELD_NUMBER: _ClassVar[int]
    ids: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, ids: _Optional[_Iterable[str]] = ...) -> None: ...

class ListLiveMetricsResponse(_message.Message):
    __slots__ = ("items",)
    ITEMS_FIELD_NUMBER: _ClassVar[int]
    items: _containers.RepeatedCompositeFieldContainer[SandboxLiveMetrics]
    def __init__(self, items: _Optional[_Iterable[_Union[SandboxLiveMetrics, _Mapping]]] = ...) -> None: ...

class SandboxLiveMetrics(_message.Message):
    __slots__ = ("id", "metrics")
    ID_FIELD_NUMBER: _ClassVar[int]
    METRICS_FIELD_NUMBER: _ClassVar[int]
    id: str
    metrics: LiveMetrics
    def __init__(self, id: _Optional[str] = ..., metrics: _Optional[_Union[LiveMetrics, _Mapping]] = ...) -> None: ...

class LiveMetrics(_message.Message):
    __slots__ = ("running", "sampled_at", "cpu", "memory", "disk", "workspace")
    RUNNING_FIELD_NUMBER: _ClassVar[int]
    SAMPLED_AT_FIELD_NUMBER: _ClassVar[int]
    CPU_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    DISK_FIELD_NUMBER: _ClassVar[int]
    WORKSPACE_FIELD_NUMBER: _ClassVar[int]
    running: bool
    sampled_at: str
    cpu: LiveCpu
    memory: LiveResource
    disk: LiveResource
    workspace: LiveResource
    def __init__(self, running: _Optional[bool] = ..., sampled_at: _Optional[str] = ..., cpu: _Optional[_Union[LiveCpu, _Mapping]] = ..., memory: _Optional[_Union[LiveResource, _Mapping]] = ..., disk: _Optional[_Union[LiveResource, _Mapping]] = ..., workspace: _Optional[_Union[LiveResource, _Mapping]] = ...) -> None: ...

class LiveCpu(_message.Message):
    __slots__ = ("usage_usec", "cpus", "counter_id")
    USAGE_USEC_FIELD_NUMBER: _ClassVar[int]
    CPUS_FIELD_NUMBER: _ClassVar[int]
    COUNTER_ID_FIELD_NUMBER: _ClassVar[int]
    usage_usec: int
    cpus: float
    counter_id: str
    def __init__(self, usage_usec: _Optional[int] = ..., cpus: _Optional[float] = ..., counter_id: _Optional[str] = ...) -> None: ...

class LiveResource(_message.Message):
    __slots__ = ("used_bytes", "total_bytes", "source")
    USED_BYTES_FIELD_NUMBER: _ClassVar[int]
    TOTAL_BYTES_FIELD_NUMBER: _ClassVar[int]
    SOURCE_FIELD_NUMBER: _ClassVar[int]
    used_bytes: int
    total_bytes: int
    source: MetricSource
    def __init__(self, used_bytes: _Optional[int] = ..., total_bytes: _Optional[int] = ..., source: _Optional[_Union[MetricSource, str]] = ...) -> None: ...
