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
TEMPLATE_SCOPE_UNSPECIFIED: TemplateScope
TEMPLATE_SCOPE_GLOBAL: TemplateScope
TEMPLATE_SCOPE_ORGANIZATION: TemplateScope
MACHINE_KIND_UNSPECIFIED: MachineKind
MACHINE_KIND_SHARED: MachineKind
MACHINE_KIND_DEDICATED: MachineKind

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
    __slots__ = ("id", "name", "description", "registry_path", "cpu_cores", "memory_mb", "storage_gb", "machine_kind", "ingress", "icon_url", "is_public", "scope", "organization_id", "source_template_id", "created_at", "updated_at", "deleted_at")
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
    def __init__(self, id: _Optional[str] = ..., name: _Optional[str] = ..., description: _Optional[str] = ..., registry_path: _Optional[str] = ..., cpu_cores: _Optional[int] = ..., memory_mb: _Optional[int] = ..., storage_gb: _Optional[int] = ..., machine_kind: _Optional[_Union[MachineKind, str]] = ..., ingress: _Optional[_Iterable[_Union[IngressExposure, _Mapping]]] = ..., icon_url: _Optional[str] = ..., is_public: _Optional[bool] = ..., scope: _Optional[_Union[TemplateScope, str]] = ..., organization_id: _Optional[str] = ..., source_template_id: _Optional[str] = ..., created_at: _Optional[str] = ..., updated_at: _Optional[str] = ..., deleted_at: _Optional[str] = ...) -> None: ...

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
    __slots__ = ("name", "description", "registry_path", "cpu_cores", "memory_mb", "storage_gb", "ingress", "icon_url", "is_public", "scope", "organization_id", "source_template_id")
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
    def __init__(self, name: _Optional[str] = ..., description: _Optional[str] = ..., registry_path: _Optional[str] = ..., cpu_cores: _Optional[int] = ..., memory_mb: _Optional[int] = ..., storage_gb: _Optional[int] = ..., ingress: _Optional[_Iterable[_Union[IngressExposure, _Mapping]]] = ..., icon_url: _Optional[str] = ..., is_public: _Optional[bool] = ..., scope: _Optional[_Union[TemplateScope, str]] = ..., organization_id: _Optional[str] = ..., source_template_id: _Optional[str] = ...) -> None: ...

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
    __slots__ = ("input",)
    INPUT_FIELD_NUMBER: _ClassVar[int]
    input: TemplateInput
    def __init__(self, input: _Optional[_Union[TemplateInput, _Mapping]] = ...) -> None: ...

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
