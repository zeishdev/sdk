# Shared base of the Zeish clients

The Python SDK, the TypeScript SDK and `zeishctl` are built from the same three things:

| What                                                                           | Where                                                            | How a client gets it                           |
| ------------------------------------------------------------------------------ | ---------------------------------------------------------------- | ---------------------------------------------- |
| The API: services and messages                                                 | `packages/sandbox-sdk/proto`, listed in [`protos.sh`](protos.sh) | generated stubs                                |
| The rules around it: defaults, limits, error kinds, which calls may be retried | [`spec.json`](spec.json)                                         | a generated `_spec.py`, `spec.ts` or `spec.rs` |
| Behaviour of commands, files and lifecycle                                     | [`../conformance`](../conformance)                               | a runner in each SDK's tests                   |

`operations` in `spec.json` is the public surface: every method of the SDKs with its arguments.
Tests in each SDK compare it with the code, so an operation or argument cannot be added to
one SDK only. Names are in snake case, and TypeScript uses camel case for the same words.
Durations are seconds in Python and milliseconds in TypeScript.

## Changing something

1. Edit `spec.json`, then run `node sdks/spec/generate.mjs`.
2. Change the SDKs until `sdks/spec/check.sh` passes.

| To                              | Edit                                                                                                                                                                               |
| ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Add an operation or argument    | `operations`                                                                                                                                                                       |
| Retry a call                    | `retry.safe` if repeating it is harmless. `retry.keyed` if the server replays the result for an `Idempotency-Key` (`idempotent` in its `@ConnectRpc`); the clients then send a key |
| Leave an RPC out of the clients | `not_called`, with the reason. `except` names clients that do call it                                                                                                              |
| Change a default or limit       | `constants`                                                                                                                                                                        |
