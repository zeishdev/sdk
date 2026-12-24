from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class TemplateScope(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TEMPLATE_SCOPE_UNSPECIFIED: _ClassVar[TemplateScope]
    TEMPLATE_SCOPE_GLOBAL: _ClassVar[TemplateScope]
    TEMPLATE_SCOPE_ORGANIZATION: _ClassVar[TemplateScope]

class MachineKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    MACHINE_KIND_UNSPECIFIED: _ClassVar[MachineKind]
    MACHINE_KIND_SHARED: _ClassVar[MachineKind]
    MACHINE_KIND_DEDICATED: _ClassVar[MachineKind]

class TemplateImageState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TEMPLATE_IMAGE_STATE_UNSPECIFIED: _ClassVar[TemplateImageState]
    TEMPLATE_IMAGE_STATE_PENDING: _ClassVar[TemplateImageState]
    TEMPLATE_IMAGE_STATE_IMPORTING: _ClassVar[TemplateImageState]
    TEMPLATE_IMAGE_STATE_READY: _ClassVar[TemplateImageState]
    TEMPLATE_IMAGE_STATE_FAILED: _ClassVar[TemplateImageState]

class TemplateBuildState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TEMPLATE_BUILD_STATE_UNSPECIFIED: _ClassVar[TemplateBuildState]
    TEMPLATE_BUILD_STATE_QUEUED: _ClassVar[TemplateBuildState]
    TEMPLATE_BUILD_STATE_BUILDING: _ClassVar[TemplateBuildState]
    TEMPLATE_BUILD_STATE_SUCCEEDED: _ClassVar[TemplateBuildState]
    TEMPLATE_BUILD_STATE_FAILED: _ClassVar[TemplateBuildState]
TEMPLATE_SCOPE_UNSPECIFIED: TemplateScope
TEMPLATE_SCOPE_GLOBAL: TemplateScope
TEMPLATE_SCOPE_ORGANIZATION: TemplateScope
MACHINE_KIND_UNSPECIFIED: MachineKind
MACHINE_KIND_SHARED: MachineKind
MACHINE_KIND_DEDICATED: MachineKind
TEMPLATE_IMAGE_STATE_UNSPECIFIED: TemplateImageState
TEMPLATE_IMAGE_STATE_PENDING: TemplateImageState
TEMPLATE_IMAGE_STATE_IMPORTING: TemplateImageState
TEMPLATE_IMAGE_STATE_READY: TemplateImageState
TEMPLATE_IMAGE_STATE_FAILED: TemplateImageState
TEMPLATE_BUILD_STATE_UNSPECIFIED: TemplateBuildState
TEMPLATE_BUILD_STATE_QUEUED: TemplateBuildState
TEMPLATE_BUILD_STATE_BUILDING: TemplateBuildState
TEMPLATE_BUILD_STATE_SUCCEEDED: TemplateBuildState
TEMPLATE_BUILD_STATE_FAILED: TemplateBuildState

class IngressExposure(_message.Message):
    __slots__ = ("mode", "protocol", "internal_port", "external_port", "access_policy")
    MODE_FIELD_NUMBER: _ClassVar[int]
    PROTOCOL_FIELD_NUMBER: _ClassVar[int]
    INTERNAL_PORT_FIELD_NUMBER: _ClassVar[int]
    EXTERNAL_PORT_FIELD_NUMBER: _ClassVar[int]
    ACCESS_POLICY_FIELD_NUMBER: _ClassVar[int]
    mode: str
    protocol: str
    internal_port: int
    external_port: int
    access_policy: str
    def __init__(self, mode: _Optional[str] = ..., protocol: _Optional[str] = ..., internal_port: _Optional[int] = ..., external_port: _Optional[int] = ..., access_policy: _Optional[str] = ...) -> None: ...

class Template(_message.Message):
    __slots__ = ("id", "name", "description", "registry_path", "cpu_cores", "memory_mb", "storage_gb", "machine_kind", "ingress", "icon_url", "is_public", "scope", "organization_id", "source_template_id", "created_at", "updated_at", "deleted_at", "image", "build", "allowed_shapes", "guest_os")
    ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    REGISTRY_PATH_FIELD_NUMBER: _ClassVar[int]
    CPU_CORES_FIELD_NUMBER: _ClassVar[int]
    MEMORY_MB_FIELD_NUMBER: _ClassVar[int]
    STORAGE_GB_FIELD_NUMBER: _ClassVar[int]
    MACHINE_KIND_FIELD_NUMBER: _ClassVar[int]
    INGRESS_FIELD_NUMBER: _ClassVar[int]
    ICON_URL_FIELD_NUMBER: _ClassVar[int]
    IS_PUBLIC_FIELD_NUMBER: _ClassVar[int]
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    ORGANIZATION_ID_FIELD_NUMBER: _ClassVar[int]
    SOURCE_TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    UPDATED_AT_FIELD_NUMBER: _ClassVar[int]
    DELETED_AT_FIELD_NUMBER: _ClassVar[int]
    IMAGE_FIELD_NUMBER: _ClassVar[int]
    BUILD_FIELD_NUMBER: _ClassVar[int]
    ALLOWED_SHAPES_FIELD_NUMBER: _ClassVar[int]
    GUEST_OS_FIELD_NUMBER: _ClassVar[int]
    id: str
    name: str
    description: str
    registry_path: str
    cpu_cores: int
    memory_mb: int
    storage_gb: int
    machine_kind: MachineKind
    ingress: _containers.RepeatedCompositeFieldContainer[IngressExposure]
    icon_url: str
    is_public: bool
    scope: TemplateScope
    organization_id: str
    source_template_id: str
    created_at: str
    updated_at: str
    deleted_at: str
    image: TemplateImage
    build: TemplateBuild
    allowed_shapes: _containers.RepeatedCompositeFieldContainer[TemplateShape]
    guest_os: str
    def __init__(self, id: _Optional[str] = ..., name: _Optional[str] = ..., description: _Optional[str] = ..., registry_path: _Optional[str] = ..., cpu_cores: _Optional[int] = ..., memory_mb: _Optional[int] = ..., storage_gb: _Optional[int] = ..., machine_kind: _Optional[_Union[MachineKind, str]] = ..., ingress: _Optional[_Iterable[_Union[IngressExposure, _Mapping]]] = ..., icon_url: _Optional[str] = ..., is_public: _Optional[bool] = ..., scope: _Optional[_Union[TemplateScope, str]] = ..., organization_id: _Optional[str] = ..., source_template_id: _Optional[str] = ..., created_at: _Optional[str] = ..., updated_at: _Optional[str] = ..., deleted_at: _Optional[str] = ..., image: _Optional[_Union[TemplateImage, _Mapping]] = ..., build: _Optional[_Union[TemplateBuild, _Mapping]] = ..., allowed_shapes: _Optional[_Iterable[_Union[TemplateShape, _Mapping]]] = ..., guest_os: _Optional[str] = ...) -> None: ...

class TemplateShape(_message.Message):
    __slots__ = ("id", "cpu_cores", "memory_mb", "is_default")
    ID_FIELD_NUMBER: _ClassVar[int]
    CPU_CORES_FIELD_NUMBER: _ClassVar[int]
    MEMORY_MB_FIELD_NUMBER: _ClassVar[int]
    IS_DEFAULT_FIELD_NUMBER: _ClassVar[int]
    id: str
    cpu_cores: int
    memory_mb: int
    is_default: bool
    def __init__(self, id: _Optional[str] = ..., cpu_cores: _Optional[int] = ..., memory_mb: _Optional[int] = ..., is_default: _Optional[bool] = ...) -> None: ...

class TemplateImage(_message.Message):
    __slots__ = ("id", "state", "failure_reason", "pinned_ref", "source_ref", "image_digest", "index_digest", "architecture", "layer_count", "compressed_size_bytes", "entrypoint", "cmd", "env", "working_dir", "user", "region_template_version_id", "ready_at")
    ID_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    FAILURE_REASON_FIELD_NUMBER: _ClassVar[int]
    PINNED_REF_FIELD_NUMBER: _ClassVar[int]
    SOURCE_REF_FIELD_NUMBER: _ClassVar[int]
    IMAGE_DIGEST_FIELD_NUMBER: _ClassVar[int]
    INDEX_DIGEST_FIELD_NUMBER: _ClassVar[int]
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    LAYER_COUNT_FIELD_NUMBER: _ClassVar[int]
    COMPRESSED_SIZE_BYTES_FIELD_NUMBER: _ClassVar[int]
    ENTRYPOINT_FIELD_NUMBER: _ClassVar[int]
    CMD_FIELD_NUMBER: _ClassVar[int]
    ENV_FIELD_NUMBER: _ClassVar[int]
    WORKING_DIR_FIELD_NUMBER: _ClassVar[int]
    USER_FIELD_NUMBER: _ClassVar[int]
    REGION_TEMPLATE_VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    READY_AT_FIELD_NUMBER: _ClassVar[int]
    id: str
    state: TemplateImageState
    failure_reason: str
    pinned_ref: str
    source_ref: str
    image_digest: str
    index_digest: str
    architecture: str
    layer_count: int
    compressed_size_bytes: int
    entrypoint: _containers.RepeatedScalarFieldContainer[str]
    cmd: _containers.RepeatedScalarFieldContainer[str]
    env: _containers.RepeatedScalarFieldContainer[str]
    working_dir: str
    user: str
    region_template_version_id: str
    ready_at: str
    def __init__(self, id: _Optional[str] = ..., state: _Optional[_Union[TemplateImageState, str]] = ..., failure_reason: _Optional[str] = ..., pinned_ref: _Optional[str] = ..., source_ref: _Optional[str] = ..., image_digest: _Optional[str] = ..., index_digest: _Optional[str] = ..., architecture: _Optional[str] = ..., layer_count: _Optional[int] = ..., compressed_size_bytes: _Optional[int] = ..., entrypoint: _Optional[_Iterable[str]] = ..., cmd: _Optional[_Iterable[str]] = ..., env: _Optional[_Iterable[str]] = ..., working_dir: _Optional[str] = ..., user: _Optional[str] = ..., region_template_version_id: _Optional[str] = ..., ready_at: _Optional[str] = ...) -> None: ...

class TemplateBuild(_message.Message):
    __slots__ = ("id", "state", "failure_reason", "log_tail", "context_url", "dockerfile", "target", "build_args", "output_ref", "started_at", "finished_at")
    class BuildArgsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    FAILURE_REASON_FIELD_NUMBER: _ClassVar[int]
    LOG_TAIL_FIELD_NUMBER: _ClassVar[int]
    CONTEXT_URL_FIELD_NUMBER: _ClassVar[int]
    DOCKERFILE_FIELD_NUMBER: _ClassVar[int]
    TARGET_FIELD_NUMBER: _ClassVar[int]
    BUILD_ARGS_FIELD_NUMBER: _ClassVar[int]
    OUTPUT_REF_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_FIELD_NUMBER: _ClassVar[int]
    FINISHED_AT_FIELD_NUMBER: _ClassVar[int]
    id: str
    state: TemplateBuildState
    failure_reason: str
    log_tail: str
    context_url: str
    dockerfile: str
    target: str
    build_args: _containers.ScalarMap[str, str]
    output_ref: str
    started_at: str
    finished_at: str
    def __init__(self, id: _Optional[str] = ..., state: _Optional[_Union[TemplateBuildState, str]] = ..., failure_reason: _Optional[str] = ..., log_tail: _Optional[str] = ..., context_url: _Optional[str] = ..., dockerfile: _Optional[str] = ..., target: _Optional[str] = ..., build_args: _Optional[_Mapping[str, str]] = ..., output_ref: _Optional[str] = ..., started_at: _Optional[str] = ..., finished_at: _Optional[str] = ...) -> None: ...

class BuildContext(_message.Message):
    __slots__ = ("context_url", "dockerfile", "target", "build_args")
    class BuildArgsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    CONTEXT_URL_FIELD_NUMBER: _ClassVar[int]
    DOCKERFILE_FIELD_NUMBER: _ClassVar[int]
    TARGET_FIELD_NUMBER: _ClassVar[int]
    BUILD_ARGS_FIELD_NUMBER: _ClassVar[int]
    context_url: str
    dockerfile: str
    target: str
    build_args: _containers.ScalarMap[str, str]
    def __init__(self, context_url: _Optional[str] = ..., dockerfile: _Optional[str] = ..., target: _Optional[str] = ..., build_args: _Optional[_Mapping[str, str]] = ...) -> None: ...

class TemplateSource(_message.Message):
    __slots__ = ("oci_image_ref", "build_context")
    OCI_IMAGE_REF_FIELD_NUMBER: _ClassVar[int]
    BUILD_CONTEXT_FIELD_NUMBER: _ClassVar[int]
    oci_image_ref: str
    build_context: BuildContext
    def __init__(self, oci_image_ref: _Optional[str] = ..., build_context: _Optional[_Union[BuildContext, _Mapping]] = ...) -> None: ...

class TemplateVersion(_message.Message):
    __slots__ = ("id", "template_id", "version_number", "name", "description", "registry_path", "cpu_cores", "memory_mb", "storage_gb", "ingress", "icon_url", "is_public", "change_type", "reverted_from_version_id", "created_by_id", "created_at")
    ID_FIELD_NUMBER: _ClassVar[int]
    TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    VERSION_NUMBER_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    REGISTRY_PATH_FIELD_NUMBER: _ClassVar[int]
    CPU_CORES_FIELD_NUMBER: _ClassVar[int]
    MEMORY_MB_FIELD_NUMBER: _ClassVar[int]
    STORAGE_GB_FIELD_NUMBER: _ClassVar[int]
    INGRESS_FIELD_NUMBER: _ClassVar[int]
    ICON_URL_FIELD_NUMBER: _ClassVar[int]
    IS_PUBLIC_FIELD_NUMBER: _ClassVar[int]
    CHANGE_TYPE_FIELD_NUMBER: _ClassVar[int]
    REVERTED_FROM_VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    CREATED_BY_ID_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    id: str
    template_id: str
    version_number: int
    name: str
    description: str
    registry_path: str
    cpu_cores: int
    memory_mb: int
    storage_gb: int
    ingress: _containers.RepeatedCompositeFieldContainer[IngressExposure]
    icon_url: str
    is_public: bool
    change_type: str
    reverted_from_version_id: str
    created_by_id: str
    created_at: str
    def __init__(self, id: _Optional[str] = ..., template_id: _Optional[str] = ..., version_number: _Optional[int] = ..., name: _Optional[str] = ..., description: _Optional[str] = ..., registry_path: _Optional[str] = ..., cpu_cores: _Optional[int] = ..., memory_mb: _Optional[int] = ..., storage_gb: _Optional[int] = ..., ingress: _Optional[_Iterable[_Union[IngressExposure, _Mapping]]] = ..., icon_url: _Optional[str] = ..., is_public: _Optional[bool] = ..., change_type: _Optional[str] = ..., reverted_from_version_id: _Optional[str] = ..., created_by_id: _Optional[str] = ..., created_at: _Optional[str] = ...) -> None: ...

class TemplateInput(_message.Message):
    __slots__ = ("name", "description", "registry_path", "cpu_cores", "memory_mb", "storage_gb", "ingress", "icon_url", "is_public", "scope", "organization_id", "source_template_id", "guest_os")
    NAME_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    REGISTRY_PATH_FIELD_NUMBER: _ClassVar[int]
    CPU_CORES_FIELD_NUMBER: _ClassVar[int]
    MEMORY_MB_FIELD_NUMBER: _ClassVar[int]
    STORAGE_GB_FIELD_NUMBER: _ClassVar[int]
    INGRESS_FIELD_NUMBER: _ClassVar[int]
    ICON_URL_FIELD_NUMBER: _ClassVar[int]
    IS_PUBLIC_FIELD_NUMBER: _ClassVar[int]
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    ORGANIZATION_ID_FIELD_NUMBER: _ClassVar[int]
    SOURCE_TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    GUEST_OS_FIELD_NUMBER: _ClassVar[int]
    name: str
    description: str
    registry_path: str
    cpu_cores: int
    memory_mb: int
    storage_gb: int
    ingress: _containers.RepeatedCompositeFieldContainer[IngressExposure]
    icon_url: str
    is_public: bool
    scope: TemplateScope
    organization_id: str
    source_template_id: str
    guest_os: str
    def __init__(self, name: _Optional[str] = ..., description: _Optional[str] = ..., registry_path: _Optional[str] = ..., cpu_cores: _Optional[int] = ..., memory_mb: _Optional[int] = ..., storage_gb: _Optional[int] = ..., ingress: _Optional[_Iterable[_Union[IngressExposure, _Mapping]]] = ..., icon_url: _Optional[str] = ..., is_public: _Optional[bool] = ..., scope: _Optional[_Union[TemplateScope, str]] = ..., organization_id: _Optional[str] = ..., source_template_id: _Optional[str] = ..., guest_os: _Optional[str] = ...) -> None: ...

class ListTemplatesRequest(_message.Message):
    __slots__ = ("scope",)
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    scope: str
    def __init__(self, scope: _Optional[str] = ...) -> None: ...

class ListTemplatesResponse(_message.Message):
    __slots__ = ("templates",)
    TEMPLATES_FIELD_NUMBER: _ClassVar[int]
    templates: _containers.RepeatedCompositeFieldContainer[Template]
    def __init__(self, templates: _Optional[_Iterable[_Union[Template, _Mapping]]] = ...) -> None: ...

class GetTemplateRequest(_message.Message):
    __slots__ = ("id",)
    ID_FIELD_NUMBER: _ClassVar[int]
    id: str
    def __init__(self, id: _Optional[str] = ...) -> None: ...

class GetTemplateResponse(_message.Message):
    __slots__ = ("template",)
    TEMPLATE_FIELD_NUMBER: _ClassVar[int]
    template: Template
    def __init__(self, template: _Optional[_Union[Template, _Mapping]] = ...) -> None: ...

class CreateTemplateRequest(_message.Message):
    __slots__ = ("input", "source")
    INPUT_FIELD_NUMBER: _ClassVar[int]
    SOURCE_FIELD_NUMBER: _ClassVar[int]
    input: TemplateInput
    source: TemplateSource
    def __init__(self, input: _Optional[_Union[TemplateInput, _Mapping]] = ..., source: _Optional[_Union[TemplateSource, _Mapping]] = ...) -> None: ...

class CreateTemplateResponse(_message.Message):
    __slots__ = ("template",)
    TEMPLATE_FIELD_NUMBER: _ClassVar[int]
    template: Template
    def __init__(self, template: _Optional[_Union[Template, _Mapping]] = ...) -> None: ...

class UpdateTemplateRequest(_message.Message):
    __slots__ = ("id", "name", "description", "registry_path", "cpu_cores", "memory_mb", "storage_gb", "ingress", "icon_url", "is_public", "scope", "organization_id", "source_template_id", "set_ingress")
    ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    REGISTRY_PATH_FIELD_NUMBER: _ClassVar[int]
    CPU_CORES_FIELD_NUMBER: _ClassVar[int]
    MEMORY_MB_FIELD_NUMBER: _ClassVar[int]
    STORAGE_GB_FIELD_NUMBER: _ClassVar[int]
    INGRESS_FIELD_NUMBER: _ClassVar[int]
    ICON_URL_FIELD_NUMBER: _ClassVar[int]
    IS_PUBLIC_FIELD_NUMBER: _ClassVar[int]
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    ORGANIZATION_ID_FIELD_NUMBER: _ClassVar[int]
    SOURCE_TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    SET_INGRESS_FIELD_NUMBER: _ClassVar[int]
    id: str
    name: str
    description: str
    registry_path: str
    cpu_cores: int
    memory_mb: int
    storage_gb: int
    ingress: _containers.RepeatedCompositeFieldContainer[IngressExposure]
    icon_url: str
    is_public: bool
    scope: TemplateScope
    organization_id: str
    source_template_id: str
    set_ingress: bool
    def __init__(self, id: _Optional[str] = ..., name: _Optional[str] = ..., description: _Optional[str] = ..., registry_path: _Optional[str] = ..., cpu_cores: _Optional[int] = ..., memory_mb: _Optional[int] = ..., storage_gb: _Optional[int] = ..., ingress: _Optional[_Iterable[_Union[IngressExposure, _Mapping]]] = ..., icon_url: _Optional[str] = ..., is_public: _Optional[bool] = ..., scope: _Optional[_Union[TemplateScope, str]] = ..., organization_id: _Optional[str] = ..., source_template_id: _Optional[str] = ..., set_ingress: _Optional[bool] = ...) -> None: ...

class UpdateTemplateResponse(_message.Message):
    __slots__ = ("template",)
    TEMPLATE_FIELD_NUMBER: _ClassVar[int]
    template: Template
    def __init__(self, template: _Optional[_Union[Template, _Mapping]] = ...) -> None: ...

class AdminUpdateTemplateRequest(_message.Message):
    __slots__ = ("id", "name", "description", "registry_path", "cpu_cores", "memory_mb", "storage_gb", "ingress", "icon_url", "is_public", "set_ingress")
    ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    REGISTRY_PATH_FIELD_NUMBER: _ClassVar[int]
    CPU_CORES_FIELD_NUMBER: _ClassVar[int]
    MEMORY_MB_FIELD_NUMBER: _ClassVar[int]
    STORAGE_GB_FIELD_NUMBER: _ClassVar[int]
    INGRESS_FIELD_NUMBER: _ClassVar[int]
    ICON_URL_FIELD_NUMBER: _ClassVar[int]
    IS_PUBLIC_FIELD_NUMBER: _ClassVar[int]
    SET_INGRESS_FIELD_NUMBER: _ClassVar[int]
    id: str
    name: str
    description: str
    registry_path: str
    cpu_cores: int
    memory_mb: int
    storage_gb: int
    ingress: _containers.RepeatedCompositeFieldContainer[IngressExposure]
    icon_url: str
    is_public: bool
    set_ingress: bool
    def __init__(self, id: _Optional[str] = ..., name: _Optional[str] = ..., description: _Optional[str] = ..., registry_path: _Optional[str] = ..., cpu_cores: _Optional[int] = ..., memory_mb: _Optional[int] = ..., storage_gb: _Optional[int] = ..., ingress: _Optional[_Iterable[_Union[IngressExposure, _Mapping]]] = ..., icon_url: _Optional[str] = ..., is_public: _Optional[bool] = ..., set_ingress: _Optional[bool] = ...) -> None: ...

class AdminUpdateTemplateResponse(_message.Message):
    __slots__ = ("template",)
    TEMPLATE_FIELD_NUMBER: _ClassVar[int]
    template: Template
    def __init__(self, template: _Optional[_Union[Template, _Mapping]] = ...) -> None: ...

class DeleteTemplateRequest(_message.Message):
    __slots__ = ("id",)
    ID_FIELD_NUMBER: _ClassVar[int]
    id: str
    def __init__(self, id: _Optional[str] = ...) -> None: ...

class DeleteTemplateResponse(_message.Message):
    __slots__ = ("template",)
    TEMPLATE_FIELD_NUMBER: _ClassVar[int]
    template: Template
    def __init__(self, template: _Optional[_Union[Template, _Mapping]] = ...) -> None: ...

class ListTemplateVersionsRequest(_message.Message):
    __slots__ = ("id",)
    ID_FIELD_NUMBER: _ClassVar[int]
    id: str
    def __init__(self, id: _Optional[str] = ...) -> None: ...

class ListTemplateVersionsResponse(_message.Message):
    __slots__ = ("versions",)
    VERSIONS_FIELD_NUMBER: _ClassVar[int]
    versions: _containers.RepeatedCompositeFieldContainer[TemplateVersion]
    def __init__(self, versions: _Optional[_Iterable[_Union[TemplateVersion, _Mapping]]] = ...) -> None: ...

class RevertTemplateRequest(_message.Message):
    __slots__ = ("id", "version_id")
    ID_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    id: str
    version_id: str
    def __init__(self, id: _Optional[str] = ..., version_id: _Optional[str] = ...) -> None: ...

class RevertTemplateResponse(_message.Message):
    __slots__ = ("template",)
    TEMPLATE_FIELD_NUMBER: _ClassVar[int]
    template: Template
    def __init__(self, template: _Optional[_Union[Template, _Mapping]] = ...) -> None: ...
