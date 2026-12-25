# Sourced by each SDK's generate.sh, so that every SDK is generated from the same files.
# Sets PROTO_SRC to a directory, PROTO_PATHS and PROTO_REF. Needs SDKS_ROOT and STAGE, a
# temporary directory of the caller.
#
# In the cloud repo the definitions are in packages/sandbox-sdk/proto. Set
# ZEISH_PROTO_SRC to generate from elsewhere, a directory or a module such as
# `buf.build/zeish/zeish:<label>`.

PROTO_PATHS=(
  zeish/desktop         # DesktopService, served on the data plane
  zeish/events          # EventService, served on the data plane
  zeish/sandbox/control
  zeish/sandbox/data
  zeish/sandbox/exec
  zeish/sandbox/policy  # imported by control
  zeish/sandbox/session # imported by control, exec and data
  # Not admin.proto, which is for platform operators.
  zeish/cloud/control/v1/app.proto
  zeish/cloud/control/v1/audit.proto
  zeish/cloud/control/v1/auth.proto
  zeish/cloud/control/v1/billing.proto
  zeish/cloud/control/v1/files.proto
  zeish/cloud/control/v1/internet_policy.proto
  zeish/cloud/control/v1/limits.proto
  zeish/cloud/control/v1/organizations.proto
  zeish/cloud/control/v1/programmatic_access.proto
  zeish/cloud/control/v1/resources.proto
  zeish/cloud/control/v1/secrets.proto
  zeish/cloud/control/v1/ssh_keys.proto
  zeish/cloud/control/v1/support.proto
  zeish/cloud/control/v1/templates.proto
  zeish/cloud/control/v1/usage.proto
  zeish/cloud/control/v1/users.proto
)

PROTO_SRC="${ZEISH_PROTO_SRC:-${SDKS_ROOT}/../packages/sandbox-sdk/proto}"
if [[ ! -d "${PROTO_SRC}" ]]; then
  buf export "${PROTO_SRC}" --output "${STAGE}/proto"
  PROTO_SRC="${STAGE}/proto"
fi

# A hash of the definitions, so SDKs with the same PROTO_REF speak the same API.
PROTO_REF="$(cd "${PROTO_SRC}" && find "${PROTO_PATHS[@]}" -name '*.proto' | LC_ALL=C sort |
  xargs cat | shasum -a 256 | cut -c1-16)"
