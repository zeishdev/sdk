from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class WorkloadClass(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WORKLOAD_CLASS_UNSPECIFIED: _ClassVar[WorkloadClass]
    WORKLOAD_CLASS_AGENT: _ClassVar[WorkloadClass]
    WORKLOAD_CLASS_SERVICE: _ClassVar[WorkloadClass]
WORKLOAD_CLASS_UNSPECIFIED: WorkloadClass
WORKLOAD_CLASS_AGENT: WorkloadClass
WORKLOAD_CLASS_SERVICE: WorkloadClass

class NetworkPolicyBinding(_message.Message):
    __slots__ = ("legacy_network", "profile")
    LEGACY_NETWORK_FIELD_NUMBER: _ClassVar[int]
    PROFILE_FIELD_NUMBER: _ClassVar[int]
    legacy_network: LegacyNetworkBinding
    profile: ProfileBinding
    def __init__(self, legacy_network: _Optional[_Union[LegacyNetworkBinding, _Mapping]] = ..., profile: _Optional[_Union[ProfileBinding, _Mapping]] = ...) -> None: ...

class LegacyNetworkBinding(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class ProfileBinding(_message.Message):
    __slots__ = ("profile_id", "profile_version", "profile_digest")
    PROFILE_ID_FIELD_NUMBER: _ClassVar[int]
    PROFILE_VERSION_FIELD_NUMBER: _ClassVar[int]
    PROFILE_DIGEST_FIELD_NUMBER: _ClassVar[int]
    profile_id: str
    profile_version: str
    profile_digest: str
    def __init__(self, profile_id: _Optional[str] = ..., profile_version: _Optional[str] = ..., profile_digest: _Optional[str] = ...) -> None: ...
