"""Organization APIs (secrets, SSH keys, API keys, networks, volumes, regions) against the fake."""

from __future__ import annotations

import json

import pytest
from fake_backend import FakeBackend
from zeish.cloud.control.v1 import resources_pb2 as rpb

import zeish


@pytest.fixture
def fake() -> FakeBackend:
    return FakeBackend()


def _client(fake: FakeBackend) -> zeish.AsyncZeish:
    return zeish.AsyncZeish("test-key", backend=fake)


def last(fake: FakeBackend, method: str):
    return next(req for name, req in reversed(fake.cloud_calls) if name == method)


async def test_secrets_send_the_json_payload_the_api_expects(fake: FakeBackend) -> None:
    fake.cloud_replies["create_secret"] = {"id": "sec_1", "name": "db"}
    async with _client(fake) as z:
        created = await z.secrets.create("db", "hunter2", provider_key="prod/db")
        assert created == {"id": "sec_1", "name": "db"}
        req = last(fake, "create_secret")
        assert json.loads(req.json) == {
            "name": "db",
            "provider": "vault",
            "providerKey": "prod/db",
            "format": "plaintext",
            "value": "hunter2",
        }

        await z.secrets.update("sec_1", value="new", version="2")
        req = last(fake, "update_secret")
        assert req.secret_id == "sec_1"
        assert json.loads(req.json) == {"value": "new", "version": "2"}
        with pytest.raises(ValueError, match="nothing to update"):
            await z.secrets.update("sec_1")

        await z.secrets.get("sec_1")
        await z.secrets.delete("sec_1")
        assert last(fake, "get_secret").secret_id == "sec_1"
        assert last(fake, "delete_secret").secret_id == "sec_1"


async def test_secret_listing_returns_decoded_json(fake: FakeBackend) -> None:
    fake.cloud_replies["list_secrets"] = [{"id": "a"}, {"id": "b"}]
    async with _client(fake) as z:
        assert [s["id"] for s in await z.secrets.list()] == ["a", "b"]


async def test_secret_grants_and_leases(fake: FakeBackend) -> None:
    async with _client(fake) as z:
        await z.secrets.grant("sec_1", "sbx_1", env="DB_URL", mode="startup")
        req = last(fake, "grant_secret")
        assert req.secret_id == "sec_1"
        assert json.loads(req.json) == {
            "sandboxId": "sbx_1",
            "target": "env",
            "targetName": "DB_URL",
            "mode": "startup",
        }
        with pytest.raises(ValueError, match="exactly one"):
            await z.secrets.grant("sec_1", "sbx_1")
        with pytest.raises(ValueError, match="exactly one"):
            await z.secrets.grant("sec_1", "sbx_1", env="A", file="/b")

        await z.secrets.add_grant("sbx_1", "sec_2", file="/run/key")
        req = last(fake, "grant_sandbox_secret")
        assert req.sandbox_id == "sbx_1"
        assert json.loads(req.json) == {
            "secretId": "sec_2",
            "target": "file",
            "targetName": "/run/key",
        }

        await z.secrets.list_grants("sbx_1")
        await z.secrets.revoke_grant("sbx_1", "grant_1")
        assert last(fake, "list_sandbox_secret_grants").sandbox_id == "sbx_1"
        assert last(fake, "revoke_sandbox_secret").grant_id == "grant_1"

        await z.secrets.lease("sbx_1")
        req = last(fake, "mint_secret_lease")
        assert req.sandbox_id == "sbx_1"
        assert json.loads(req.json) == {"operation": "command"}


async def test_ssh_keys(fake: FakeBackend) -> None:
    fake.cloud_replies["list_ssh_keys"] = [{"id": "k1"}]
    async with _client(fake) as z:
        assert await z.ssh_keys.list() == [{"id": "k1"}]
        await z.ssh_keys.add("laptop", "ssh-ed25519 AAAA")
        req = last(fake, "create_ssh_key")
        assert (req.name, req.public_key, req.is_managed) == ("laptop", "ssh-ed25519 AAAA", False)
        await z.ssh_keys.create_managed("agent")
        req = last(fake, "create_ssh_key")
        assert (req.name, req.public_key, req.is_managed) == ("agent", "", True)
        await z.ssh_keys.delete("k1")
        assert last(fake, "delete_ssh_key").id == "k1"


async def test_api_keys_and_identity_mappings(fake: FakeBackend) -> None:
    async with _client(fake) as z:
        await z.api_keys.create("ci", ["MACHINE_READ"], expires_at="2027-01-01T00:00:00Z")
        assert json.loads(last(fake, "create_api_key").json) == {
            "name": "ci",
            "permissions": ["MACHINE_READ"],
            "expiresAt": "2027-01-01T00:00:00Z",
        }
        await z.api_keys.list()
        await z.api_keys.revoke("key_1")
        assert last(fake, "revoke_api_key").api_key_id == "key_1"

        await z.api_keys.list_identity_mappings(provider="arin")
        assert last(fake, "list_external_identity_mappings").provider == "arin"
        await z.api_keys.create_identity_mapping("org", "ext", "usr")
        assert json.loads(last(fake, "create_external_identity_mapping").json) == {
            "provider": "arin",
            "externalOrganizationId": "org",
            "externalUserId": "ext",
            "userId": "usr",
        }
        await z.api_keys.delete_identity_mapping("map_1")
        assert last(fake, "delete_external_identity_mapping").mapping_id == "map_1"


async def test_networks(fake: FakeBackend) -> None:
    net = rpb.Network(id="net_1", name="n", slug="n", region="fra")
    fake.cloud_replies["list_networks"] = rpb.ListNetworksResponse(networks=[net])
    fake.cloud_replies["create_network"] = rpb.CreateNetworkResponse(network=net)
    fake.cloud_replies["update_network"] = rpb.UpdateNetworkResponse(network=net)
    fake.cloud_replies["get_network"] = rpb.GetNetworkResponse(network=net)
    fake.cloud_replies["delete_network"] = rpb.DeleteNetworkResponse(network=net)
    async with _client(fake) as z:
        assert [n.id for n in await z.networks.list()] == ["net_1"]
        made = await z.networks.create("n", "fra", slug="n")
        assert made == zeish.Network("net_1", "n", "n", "fra", "")
        req = last(fake, "create_network")
        assert (req.input.name, req.input.region, req.input.slug) == ("n", "fra", "n")

        await z.networks.update("net_1", name="m")
        req = last(fake, "update_network")
        assert req.name == "m" and not req.HasField("slug") and not req.HasField("region")
        with pytest.raises(ValueError, match="nothing to update"):
            await z.networks.update("net_1")

        await z.networks.get("net_1")
        await z.networks.delete("net_1")
        assert last(fake, "get_network").id == "net_1"
        assert last(fake, "delete_network").id == "net_1"


async def test_volumes_and_regions(fake: FakeBackend) -> None:
    vol = rpb.Volume(id="vol_1", name="v", slug="v", region="fra", size_gb=10)
    fake.cloud_replies["create_volume"] = rpb.CreateVolumeResponse(volume=vol)
    fake.cloud_replies["list_volumes"] = rpb.ListVolumesResponse(volumes=[vol])
    fake.cloud_replies["update_volume"] = rpb.UpdateVolumeResponse(volume=vol)
    fake.cloud_replies["get_volume"] = rpb.GetVolumeResponse(volume=vol)
    fake.cloud_replies["delete_volume"] = rpb.DeleteVolumeResponse(volume=vol)
    fake.cloud_replies["list_regions"] = rpb.ListRegionsResponse(
        regions=[rpb.Region(id="fra", name="Frankfurt", location="DE")]
    )
    async with _client(fake) as z:
        made = await z.volumes.create("v", "fra", 10)
        assert made.size_gb == 10
        req = last(fake, "create_volume")
        assert (req.input.name, req.input.region, req.input.size_gb) == ("v", "fra", 10)
        assert [v.id for v in await z.volumes.list()] == ["vol_1"]

        await z.volumes.update("vol_1", size_gb=20)
        req = last(fake, "update_volume")
        assert req.size_gb == 20 and not req.HasField("name")
        with pytest.raises(ValueError, match="nothing to update"):
            await z.volumes.update("vol_1")
        await z.volumes.get("vol_1")
        await z.volumes.delete("vol_1")
        assert last(fake, "delete_volume").id == "vol_1"

        assert await z.regions.list() == [zeish.Region("fra", "Frankfurt", "DE")]


def test_sync_client_exposes_the_same_namespaces(fake: FakeBackend) -> None:
    fake.cloud_replies["list_secrets"] = [{"id": "a"}]
    with zeish.Zeish("test-key", backend=fake) as z:
        assert z.secrets.list() == [{"id": "a"}]


async def test_template_writes(fake: FakeBackend) -> None:
    from zeish.cloud.control.v1 import templates_pb2 as tpb

    tmpl = tpb.Template(
        id="tmpl_1",
        name="py",
        registry_path="r/py",
        cpu_cores=2,
        memory_mb=512,
        image=tpb.TemplateImage(state=tpb.TEMPLATE_IMAGE_STATE_FAILED, failure_reason="no layer"),
        build=tpb.TemplateBuild(state=tpb.TEMPLATE_BUILD_STATE_BUILDING),
    )
    for method, cls in [
        ("create_template", tpb.CreateTemplateResponse),
        ("update_template", tpb.UpdateTemplateResponse),
        ("delete_template", tpb.DeleteTemplateResponse),
        ("revert_template", tpb.RevertTemplateResponse),
    ]:
        fake.cloud_replies[method] = cls(template=tmpl)
    fake.cloud_replies["list_template_versions"] = tpb.ListTemplateVersionsResponse(
        versions=[tpb.TemplateVersion(id="v1", template_id="tmpl_1", version_number=1)]
    )
    async with _client(fake) as z:
        made = await z.templates.create(image="python:3.12", name="py")
        assert made.id == "tmpl_1"
        assert (made.image_state, made.image_failure_reason) == ("failed", "no layer")
        assert (made.build_state, made.build_failure_reason) == ("building", "")
        req = last(fake, "create_template")
        assert req.source.oci_image_ref == "python:3.12" and req.input.name == "py"

        await z.templates.create(
            "b",
            build_context="https://github.com/o/r.git#abc",
            dockerfile="Dockerfile.dev",
            build_args={"A": "1"},
            ingress=[zeish.Ingress(8080, access="public")],
        )
        req = last(fake, "create_template")
        assert req.source.build_context.context_url.endswith("#abc")
        assert req.source.build_context.dockerfile == "Dockerfile.dev"
        assert dict(req.source.build_context.build_args) == {"A": "1"}
        assert (req.input.ingress[0].internal_port, req.input.ingress[0].access_policy) == (
            8080,
            "public",
        )
        with pytest.raises(ValueError, match="not both"):
            await z.templates.create(image="a", build_context="b")
        with pytest.raises(ValueError, match="registry_path"):
            await z.templates.create("x")

        await z.templates.update("tmpl_1", memory_mb=1024)
        req = last(fake, "update_template")
        assert req.id == "tmpl_1" and req.memory_mb == 1024 and not req.set_ingress
        await z.templates.update("tmpl_1", ingress=[])
        assert last(fake, "update_template").set_ingress is True
        with pytest.raises(ValueError, match="nothing to update"):
            await z.templates.update("tmpl_1")

        assert [v.id for v in await z.templates.versions("tmpl_1")] == ["v1"]
        await z.templates.revert("tmpl_1", "v1")
        assert last(fake, "revert_template").version_id == "v1"
        await z.templates.delete("tmpl_1")
        assert last(fake, "delete_template").id == "tmpl_1"


async def test_sandbox_control_methods(fake: FakeBackend) -> None:
    from zeish.sandbox.control.v1 import control_pb2 as cpb

    sandbox = cpb.Sandbox(id="sbx-1", name="n", status=cpb.SANDBOX_STATE_RUNNING)
    for method, cls in [
        ("update_sandbox", cpb.UpdateSandboxResponse),
        ("sync_ssh_keys", cpb.SyncSshKeysResponse),
        ("add_port", cpb.AddPortResponse),
    ]:
        fake.cloud_replies[method] = cls(sandbox=sandbox)
    async with _client(fake) as z:
        sb = zeish.AsyncSandbox(z, sandbox)

        await sb.update(name="m", cpu=2, network_id=None, labels={"a": "1"}, volume_ids=[])
        req = last(fake, "update_sandbox")
        assert (req.id, req.name, req.cpu, req.memory) == ("sbx-1", "m", 2, 0)
        assert req.clear_network_id and not req.network_id
        assert req.set_labels and dict(req.labels) == {"a": "1"}
        assert req.set_volume_ids and list(req.volume_ids) == []
        await sb.update(network_id="net_1")
        req = last(fake, "update_sandbox")
        assert req.network_id == "net_1" and not req.clear_network_id and not req.set_labels
        assert not req.allow_machine_replacement
        await sb.update(cpu=4, allow_machine_replacement=True)
        assert last(fake, "update_sandbox").allow_machine_replacement
        with pytest.raises(ValueError, match="nothing to update"):
            await sb.update()
        with pytest.raises(ValueError, match="nothing to update"):
            await sb.update(allow_machine_replacement=True)

        await sb.sync_ssh_keys()
        assert last(fake, "sync_ssh_keys").id == "sbx-1"

        await sb.add_port(8080, protocol="udp", access="public")
        req = last(fake, "add_port")
        assert req.internal_port == 8080 and req.external_port == 0
        assert req.protocol == cpb.INGRESS_PROTOCOL_UDP
        assert req.access_policy == cpb.INGRESS_ACCESS_POLICY_PUBLIC
        with pytest.raises(ValueError, match="protocol"):
            await sb.add_port(1, protocol="icmp")


async def test_sandbox_observability_and_access(fake: FakeBackend) -> None:
    from zeish.sandbox.control.v1 import control_pb2 as cpb

    fake.cloud_replies["query_logs"] = cpb.QueryLogsResponse(
        records=[cpb.LogRecord(id="l1", level="error", message="boom", attributes={"k": "v"})],
        next_cursor="c2",
        backend="store",
        histogram=[cpb.LogHistogramBucket(start="t0", counts={"error": 1})],
        facets=[cpb.LogFacet(name="level", values=[cpb.LogFacetValue(value="error", count=1)])],
    )
    fake.cloud_replies["get_metrics"] = cpb.GetMetricsResponse(metrics_json='{"cpu": [1, 2]}')
    fake.cloud_replies["create_tunnel_access"] = cpb.CreateTunnelAccessResponse(
        ws_url="wss://t", token="tok", expires_at="soon"
    )
    fake.cloud_replies["create_desktop_access"] = cpb.CreateDesktopAccessResponse(
        token="d", vnc_url="vnc", display="d1"
    )
    fake.cloud_replies["open_desktop_fork"] = cpb.OpenDesktopForkResponse(
        token="f", owner_token="own", scope="fork"
    )
    fake.cloud_replies["close_desktop_fork"] = cpb.CloseDesktopForkResponse(display="d2")
    async with _client(fake) as z:
        sb = zeish.AsyncSandbox(z, cpb.Sandbox(id="sbx-1"))

        page = await sb.query_logs("level:error", limit=50, ascending=True, histogram_buckets=10)
        req = last(fake, "query_logs")
        assert (req.query, req.limit, req.histogram_buckets) == ("level:error", 50, 10)
        assert req.direction == cpb.LOG_SORT_DIRECTION_ASCENDING
        assert page.next_cursor == "c2" and page.records[0].attributes == {"k": "v"}
        assert page.histogram == [{"start": "t0", "counts": {"error": 1}}]
        assert page.facets == {"level": {"error": 1}}
        await sb.query_logs(cursor="c2")
        assert last(fake, "query_logs").direction == cpb.LOG_SORT_DIRECTION_DESCENDING

        assert await sb.metrics(start="a", end="b", step="1m") == {"cpu": [1, 2]}
        req = last(fake, "get_metrics")
        assert (getattr(req, "from"), req.to, req.step) == ("a", "b", "1m")

        tunnel = await sb.tunnel_access(ttl_seconds=60)
        assert (tunnel.ws_url, tunnel.token) == ("wss://t", "tok")
        assert last(fake, "create_tunnel_access").ttl_seconds == 60

        desktop = await sb.desktop_access("d2")
        assert (desktop.vnc_url, last(fake, "create_desktop_access").display) == ("vnc", "d2")

        fork = await sb.open_desktop_fork(viewport=(800, 600))
        req = last(fake, "open_desktop_fork")
        assert (req.viewport_width, req.viewport_height, fork.owner_token) == (800, 600, "own")
        closed = await sb.close_desktop_fork("d2", "own")
        req = last(fake, "close_desktop_fork")
        assert (req.display, req.owner_token, closed.display) == ("d2", "own", "d2")


async def test_organizations_usage_billing(fake: FakeBackend) -> None:
    fake.cloud_replies["list_members"] = [{"id": "m1"}]
    fake.cloud_replies["get_organization_usage"] = {"sandboxes": 3}
    async with _client(fake) as z:
        assert await z.organizations.members() == [{"id": "m1"}]
        await z.organizations.list()
        await z.organizations.roles()
        await z.organizations.invites()
        await z.organizations.invite("a@example.com", "role_1")
        assert json.loads(last(fake, "invite_member").json) == {
            "email": "a@example.com",
            "roleId": "role_1",
        }
        await z.organizations.cancel_invite("inv_1")
        assert last(fake, "cancel_invite").resource_id == "inv_1"
        await z.organizations.remove_member("m1")
        assert last(fake, "remove_member").resource_id == "m1"
        await z.organizations.accept_invite("tok")
        assert last(fake, "accept_invite").token == "tok"

        assert await z.usage.organization() == {"sandboxes": 3}
        await z.usage.sandboxes(page=2, page_size=10, state="running")
        req = last(fake, "get_organization_sandbox_usage")
        assert (req.page, req.page_size, req.state) == (2, 10, "running")
        await z.usage.sandbox("sbx-1", start="a", end="b")
        req = last(fake, "get_sandbox_usage")
        assert (req.sandbox_id, getattr(req, "from"), req.to) == ("sbx-1", "a", "b")
        fake.cloud_replies["get_sandbox_state_history"] = {"spans": [{"state": "running"}]}
        history = await z.usage.state_history("sbx-1", start="a", end="b")
        assert history == {"spans": [{"state": "running"}]}
        req = last(fake, "get_sandbox_state_history")
        assert (req.sandbox_id, getattr(req, "from"), req.to) == ("sbx-1", "a", "b")

        fake.cloud_replies["list_invoices"] = {"organizationId": "o", "invoices": [{"id": "i1"}]}
        assert (await z.billing.invoices())["invoices"] == [{"id": "i1"}]
        await z.billing.usage(start="a", end="b")
        req = last(fake, "get_usage")
        assert (getattr(req, "from"), req.to) == ("a", "b")
        for call, method in [
            (z.billing.estimate, "get_estimate"),
            (z.billing.pricing, "get_pricing"),
            (z.billing.status, "get_status"),
            (z.billing.credits, "get_credits"),
            (z.billing.health, "get_health"),
        ]:
            await call()
            assert last(fake, method) is not None
        await z.billing.invoice("inv_1")
        assert last(fake, "get_invoice").invoice_id == "inv_1"
        await z.billing.portal_session(return_url="https://x")
        assert last(fake, "create_portal_session").return_url == "https://x"
        await z.billing.checkout_session("pro", success_url="s", cancel_url="c")
        req = last(fake, "create_checkout_session")
        assert (req.plan_id, req.success_url, req.cancel_url) == ("pro", "s", "c")
        await z.billing.redeem_coupon("FREE")
        assert last(fake, "redeem_coupon").code == "FREE"


async def test_limits_audit_users_auth(fake: FakeBackend) -> None:
    from zeish.cloud.control.v1 import limits_pb2 as lpb

    fake.cloud_replies["get_organization_limits"] = lpb.GetOrganizationLimitsResponse(
        limits=lpb.OrganizationLimits(max_sandboxes=5)
    )
    fake.cloud_replies["update_organization_limits"] = lpb.UpdateOrganizationLimitsResponse(
        limits=lpb.OrganizationLimits(max_sandboxes=10)
    )
    fake.cloud_replies["get_current_user"] = {"id": "usr_1"}
    async with _client(fake) as z:
        assert await z.limits.get() == {"maxSandboxes": 5}
        assert await z.limits.update(max_sandboxes=10, clear=["max_cpu_cores"]) == {
            "maxSandboxes": 10
        }
        req = last(fake, "update_organization_limits")
        assert req.max_sandboxes == 10 and req.clear_max_cpu_cores
        assert not req.HasField("max_memory_mb")
        for bad in (
            {"max_nope": 1},
            {"clear": ["max_nope"]},
            {"max_sandboxes": 1, "clear": ["max_sandboxes"]},
            {},
        ):
            with pytest.raises(ValueError):
                await z.limits.update(**bad)

        fake.cloud_replies["get_logs"] = [{"id": "a1"}]
        assert await z.audit.logs(limit=20, offset=40) == [{"id": "a1"}]
        req = last(fake, "get_logs")
        assert (req.limit, req.offset) == (20, 40)
        assert await z.users.current() == {"id": "usr_1"}
        await z.auth.check_permissions()
        assert last(fake, "check_permissions") is not None


async def test_internet_policies(fake: FakeBackend) -> None:
    fake.cloud_replies["get_organization_policy"] = {"mode": "allow_all"}
    async with _client(fake) as z:
        assert await z.internet_policies.get() == {"mode": "allow_all"}
        await z.internet_policies.list()
        await z.internet_policies.get(template_id="tmpl_1")
        assert last(fake, "get_template_policy").template_id == "tmpl_1"
        await z.internet_policies.get(sandbox_id="sbx_1")
        assert last(fake, "get_sandbox_policy").sandbox_id == "sbx_1"

        await z.internet_policies.set(zeish.InternetPolicy.deny_all())
        assert json.loads(last(fake, "update_organization_policy").json)
        await z.internet_policies.set({"mode": "allow_all"}, template_id="tmpl_1")
        req = last(fake, "update_template_policy")
        assert (req.template_id, json.loads(req.json)) == ("tmpl_1", {"mode": "allow_all"})
        await z.internet_policies.set(None, sandbox_id="sbx_1")
        assert fake.policy_rules["sbx_1"] == "null"
        await z.internet_policies.set(None, template_id="tmpl_1")
        assert last(fake, "update_template_policy").json == "null"
        with pytest.raises(ValueError, match="organization rule"):
            await z.internet_policies.set(None)
        with pytest.raises(ValueError, match="not both"):
            await z.internet_policies.get(sandbox_id="a", template_id="b")


async def test_volume_files(fake: FakeBackend) -> None:
    fake.cloud_replies["list_volume_directory"] = [{"name": "a.txt"}]
    fake.cloud_replies["read_volume_file"] = {"content": "hello"}
    async with _client(fake) as z:
        assert await z.volumes.list_files("vol_1") == [{"name": "a.txt"}]
        req = last(fake, "list_volume_directory")
        assert (req.volume_id, req.path) == ("vol_1", "/")
        assert await z.volumes.read_file("vol_1", "/a.txt") == "hello"
        assert last(fake, "read_volume_file").path == "/a.txt"


async def test_workspace_diff_rename_and_artifacts(fake: FakeBackend) -> None:
    from zeish.sandbox.data.v1 import data_pb2 as dpb

    diff = dpb.GetDiffResponse(
        changes=[
            dpb.ArtifactChange(
                path="a.txt",
                kind=dpb.ARTIFACT_CHANGE_KIND_MODIFIED,
                size_bytes=3,
                modified_at_unix_ms=7,
            )
        ],
        baseline_created=True,
    )
    fake.cloud_replies.update(
        {
            "rename_path": dpb.RenamePathResponse(metadata=dpb.FileMetadata(path="b", name="b")),
            "get_workspace_changes_hash": dpb.GetWorkspaceChangesHashResponse(
                hash="abc", file_count=2
            ),
            "get_diff": diff,
            "batch_get_diff": dpb.BatchGetDiffResponse(results={"src": diff}),
            "list_artifacts": dpb.ListArtifactsResponse(
                entries=[dpb.FileMetadata(path="out/x", name="x")]
            ),
            "persist_artifacts": dpb.PersistArtifactsResponse(
                archive_path="/a.tgz", size_bytes=9, sha256="h"
            ),
            "restore_artifacts": dpb.RestoreArtifactsResponse(file_count=4),
            "list_stored_artifacts": dpb.ListStoredArtifactsResponse(
                artifacts=[
                    dpb.StoredArtifact(name="n", size_bytes=1, created_at_unix_ms=2, sha256="s")
                ]
            ),
        }
    )
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        assert (await sb.files.rename("a", "b", overwrite=True)).path == "b"
        req = last(fake, "rename_path")
        assert (req.source_path, req.destination_path, req.overwrite) == ("a", "b", True)

        assert await sb.files.changes_hash("src") == zeish.WorkspaceHash("abc", 2)
        assert last(fake, "get_workspace_changes_hash").path == "src"

        result = await sb.files.diff("src", refresh_baseline=True)
        assert result.baseline_created
        assert result.changes == [zeish.FileChange("a.txt", "modified", 3, 7)]
        assert last(fake, "get_diff").refresh_baseline
        batch = await sb.files.batch_diff(["src"])
        assert batch["src"].changes[0].path == "a.txt"
        assert list(last(fake, "batch_get_diff").paths) == ["src"]

        assert [f.path for f in await sb.artifacts.list("out")] == ["out/x"]
        archive = await sb.artifacts.persist("run1", ["out"])
        assert archive == zeish.ArtifactArchive("/a.tgz", 9, "h")
        req = last(fake, "persist_artifacts")
        assert (req.name, list(req.paths)) == ("run1", ["out"])
        assert await sb.artifacts.restore("run1", "dest") == 4
        assert last(fake, "restore_artifacts").destination == "dest"
        assert await sb.artifacts.stored() == [zeish.StoredArtifact("n", 1, 2, "s")]


async def test_terminal_streams_both_ways(fake: FakeBackend) -> None:
    from zeish.sandbox.exec.v1 import exec_pb2 as epb

    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        async with sb.exec.terminal("bash", cols=100, rows=30, cwd="/tmp") as term:
            await term.write("hello\n")
            await term.resize(120, 40)
            await term.write(b"exit\n")
            out = b"".join([chunk async for chunk in term])
        assert out == b"HELLO\n"
        assert term.exit_code == 7
        sent = [req for name, req in fake.cloud_calls if name == "open_terminal"]
        assert sent[0].open.working_dir == "/tmp"
        assert sent[0].open.shell == "bash"
        assert (sent[1].resize.cols, sent[1].resize.rows) == (100, 30)
        assert epb.TerminalSize(cols=120, rows=40) == sent[3].resize


async def test_watch_events(fake: FakeBackend) -> None:
    from zeish.events.v1 import events_pb2 as evpb

    fake.cloud_replies["watch_events"] = [
        evpb.Event(
            kind=evpb.EVENT_KIND_EXECUTION_STARTED,
            sandbox_id="sbx",
            timestamp_unix_ms=5,
            attributes={"k": "v"},
        ),
        evpb.Event(kind=evpb.EVENT_KIND_SANDBOX_STOPPED, message="bye"),
    ]
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        events = [e async for e in sb.watch_events(after_cursor="c1")]
        assert [e.kind for e in events] == ["execution_started", "sandbox_stopped"]
        assert (events[0].timestamp_ms, events[0].attributes) == (5, {"k": "v"})
        assert events[1].message == "bye"
        req = last(fake, "watch_events")
        assert (req.sandbox_id, req.after_cursor) == (sb.id, "c1")


async def test_terminal_closes_while_a_reader_waits_on_an_idle_shell(fake: FakeBackend) -> None:
    import asyncio

    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        async with sb.exec.terminal("bash") as term:
            seen: list[bytes] = []

            async def reader() -> None:
                async for chunk in term:
                    seen.append(chunk)

            task = asyncio.create_task(reader())
            await asyncio.sleep(0.05)  # the shell is idle: the reader is mid-receive
        # leaving the context closes the stream without raising and ends the reader
        await asyncio.wait_for(task, 2)
        assert seen == []


async def test_terminal_close_before_the_pump_starts_wakes_the_reader(fake: FakeBackend) -> None:
    import asyncio

    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        term = sb.exec.terminal("bash")
        await term.__aenter__()
        seen: list[bytes] = []

        async def reader() -> None:
            async for chunk in term:
                seen.append(chunk)

        task = asyncio.create_task(reader())
        await term.close()  # nothing has run yet: the pump is cancelled before it starts
        await asyncio.wait_for(task, 2)
        assert seen == []


def test_sync_terminal_is_a_context_manager_and_iterable(fake: FakeBackend) -> None:
    with zeish.Zeish("test-key", backend=fake) as z:
        sb = z.sandboxes.create(template="t")
        with sb.exec.terminal("bash") as term:
            term.write("hello\n")
            term.write("exit\n")
            out = b"".join(term)
        assert out == b"HELLO\n"
        assert term.exit_code == 7


async def test_support_tickets(fake: FakeBackend) -> None:
    fake.cloud_replies["list_tickets"] = {"tickets": [{"id": "t1"}], "attachmentsEnabled": True}
    fake.cloud_replies["get_ticket"] = {"id": "t1", "messages": []}
    fake.cloud_replies["create_ticket"] = {"id": "t2"}
    async with _client(fake) as z:
        assert await z.support.list() == [{"id": "t1"}]
        assert (await z.support.get("t1"))["id"] == "t1"
        assert last(fake, "get_ticket").ticket_id == "t1"
        assert await z.support.create("broken", "details", sandbox_id="sbx") == {"id": "t2"}
        req = last(fake, "create_ticket")
        assert (req.subject, req.body, req.sandbox_id) == ("broken", "details", "sbx")
        await z.support.reply("t1", "more")
        req = last(fake, "reply_ticket")
        assert (req.ticket_id, req.body) == ("t1", "more")
        await z.support.resolve("t1")
        assert last(fake, "resolve_ticket").ticket_id == "t1"


async def test_support_attachments(fake: FakeBackend, tmp_path) -> None:
    from zeish.cloud.control.v1 import support_pb2 as supb

    fake.cloud_replies["upload_attachment"] = {"id": "a1", "fileName": "log.txt", "size": 5}
    fake.cloud_replies["download_attachment"] = supb.SupportAttachmentContent(
        file_name="log.txt", content_type="text/plain", content=b"hello"
    )
    path = tmp_path / "log.txt"
    path.write_bytes(b"hello")
    async with _client(fake) as z:
        assert (await z.support.attach("t1", "m1", path))["id"] == "a1"
        req = last(fake, "upload_attachment")
        assert (req.ticket_id, req.message_id, req.file_name) == ("t1", "m1", "log.txt")
        assert req.content == b"hello"
        await z.support.attach("t1", "m1", b"raw", file_name="raw.bin")
        assert last(fake, "upload_attachment").file_name == "raw.bin"
        with pytest.raises(ValueError):
            await z.support.attach("t1", "m1", b"raw")
        assert await z.support.download("a1") == zeish.SupportFile(
            "log.txt", "text/plain", b"hello"
        )
        assert last(fake, "download_attachment").attachment_id == "a1"


async def test_volume_download_link(fake: FakeBackend) -> None:
    fake.cloud_replies["create_volume_download_link"] = {
        "path": "/api/v1/volume-downloads/tok",
        "expiresInSeconds": 60,
    }
    async with _client(fake) as z:
        link = await z.volumes.download_link("vol1")
        assert link == zeish.VolumeDownloadLink(
            f"{z.options.api_url}/api/v1/volume-downloads/tok", 60
        )
        assert last(fake, "create_volume_download_link").volume_id == "vol1"


async def test_desktop(fake: FakeBackend) -> None:
    from zeish.desktop.v1 import desktop_pb2 as dk

    shot = dk.Screenshot(data=b"png", width=10, height=20, display="d1", captured_at_unix_ms=9)
    fake.cloud_replies.update(
        {
            "get_desktop_capabilities": dk.GetDesktopCapabilitiesResponse(
                display_available=True, screenshot=True, clipboard=True, missing=["vnc"]
            ),
            "perform_actions": dk.PerformActionsResponse(
                action_count=3,
                duration_ms=12,
                screenshot=shot,
                cursor_position=dk.Coordinate(x=4, y=5),
                error="boom",
                failed_action_index=1,
            ),
            "screenshot": dk.ScreenshotResponse(screenshot=shot),
            "get_cursor_position": dk.GetCursorPositionResponse(
                cursor_position=dk.Coordinate(x=1, y=2)
            ),
            "get_clipboard": dk.GetClipboardResponse(text="clip"),
            "open_desktop_session": dk.OpenDesktopSessionResponse(
                session=dk.DesktopSession(display="d2", display_number=2, cdp_port=9224)
            ),
            "get_desktop_session": dk.GetDesktopSessionResponse(
                session=dk.DesktopSession(display="d2")
            ),
            "list_desktop_sessions": dk.ListDesktopSessionsResponse(
                sessions=[dk.DesktopSession(display="d1"), dk.DesktopSession(display="d2")]
            ),
            "prepare_browser": dk.PrepareBrowserResponse(
                cdp_ready=True, cdp_port=9222, chrome_version="1"
            ),
            "new_window": dk.NewWindowResponse(cdp_port=9222, cdp_ws_url="ws://x"),
            "navigate_url": dk.NavigateUrlResponse(target_id="tgt"),
            "get_browser_status": dk.GetBrowserStatusResponse(
                running=True, cdp_ready=True, restart_count=2
            ),
        }
    )
    async with _client(fake) as z:
        d = (await z.sandboxes.create(template="t")).desktop
        fake.display_owners["d3"] = "own-1"
        caps = await d.capabilities()
        # the desktop surface got its own credential, not the sandbox grant
        assert last(fake, "create_desktop_access").id
        assert caps.display_available and caps.clipboard and caps.missing == ["vnc"]

        result = await d.act(
            [
                zeish.Click(10, 20, button="right", count=2, modifiers="ctrl"),
                zeish.TypeText("hi"),
                zeish.PressKey("Return", hold_ms=5),
                zeish.Scroll(1, 2, "up", 4),
                zeish.Drag([(0, 0), (5, 5)]),
                zeish.MouseMove(3, 3),
                zeish.MouseDown(),
                zeish.MouseUp("middle"),
                zeish.Wait(50),
                zeish.TakeScreenshot(),
                zeish.CursorPosition(),
            ],
            display="d2",
            description="demo",
        )
        assert not result.ok and result.failed_index == 1 and result.cursor == (4, 5)
        assert result.screenshot == zeish.DesktopScreenshot(b"png", 10, 20, "d1", 9)
        req = last(fake, "perform_actions")
        assert (req.display, req.description) == ("d2", "demo")
        kinds = [a.WhichOneof("action") for a in req.actions]
        assert kinds == [
            "click", "type", "key", "scroll", "drag", "mouse_move", "mouse_down", "mouse_up",
            "wait", "screenshot", "cursor_position",
        ]  # fmt: skip
        click = req.actions[0].click
        assert (click.coordinate.x, click.button, click.count, click.modifier_keys) == (
            10,
            dk.MOUSE_BUTTON_RIGHT,
            2,
            "ctrl",
        )
        assert req.actions[3].scroll.direction == dk.SCROLL_DIRECTION_UP
        with pytest.raises(ValueError):
            await d.act([zeish.Click(0, 0, button="nope")])

        with pytest.raises(zeish.ZeishError):
            await d.screenshot("d3")
        assert (await d.screenshot("d3", owner_token="own-1")).width == 10
        assert (await d.screenshot()).width == 10
        assert await d.cursor_position() == (1, 2)
        assert await d.get_clipboard() == "clip"
        await d.set_clipboard("new", "d2")
        assert (last(fake, "set_clipboard").display, last(fake, "set_clipboard").text) == (
            "d2",
            "new",
        )

        s = await d.open_session(scope="s", owner_token="o", viewport=(800, 600))
        assert (s.display, s.cdp_port) == ("d2", 9224)
        req = last(fake, "open_desktop_session")
        assert (req.scope, req.owner_token, req.viewport_width) == ("s", "o", 800)
        assert (await d.get_session("d2")).display == "d2"
        assert [x.display for x in await d.sessions()] == ["d1", "d2"]
        await d.close_session("d2", owner_token="o")
        assert last(fake, "close_desktop_session").owner_token == "o"

        assert (await d.prepare_browser()).chrome_version == "1"
        assert (await d.new_window("https://a")).cdp_ws_url == "ws://x"
        assert await d.navigate("https://b", "d2") == "tgt"
        assert (await d.browser_status()).restart_count == 2
        await d.close_browser("d2")
        assert last(fake, "close_browser").display == "d2"
