import pytest
from app.models.errors import ApplicationError
from conftest import login
from sqlalchemy import select


def test_member_cannot_manage_connection(instance):
    _, client, _ = instance
    login(client)
    assert (
        client.put("/api/v1/workspace/source", json={"roots": ["folder"]}).status_code
        == 403
    )


def test_source_switch_invalidates_old_session_and_grants(instance):
    from app.db.models import Grant, Workspace
    from app.models.connections import SwitchInput

    _, client, sessions = instance
    login(client, "admin")
    principal = client.app.state.container.identity.authenticate(
        client.cookies["weaverag_session"], "", False
    )
    client.app.state.container.connections.switch(
        principal,
        SwitchInput(
            source="google_drive",
            organization="example.com",
            admin_email="admin@example.com",
        ),
    )
    assert client.get("/api/v1/session").status_code == 401
    with sessions() as db:
        assert all(not grant.active for grant in db.scalars(select(Grant)))
        assert db.get(Workspace, "demo").active_connection_id is None


def test_delegated_read_uses_member_token_and_denies_admin_only_access():
    import httpx
    from app.adapters.google_drive import GoogleDriveSource

    seen = []

    def respond(request):
        seen.append(request.headers.get("authorization"))
        if request.url.params.get("alt") == "media":
            return httpx.Response(403)
        return httpx.Response(
            200, json={"id": "doc", "mimeType": "text/plain", "parents": ["root"]}
        )

    source = GoogleDriveSource(httpx.MockTransport(respond))
    with pytest.raises(ApplicationError):
        source.read("member-token", "doc", ["root"])
    assert seen and all(token == "Bearer member-token" for token in seen)


def test_google_scope_escape_and_unsupported_format():
    import httpx
    from app.adapters.google_drive import GoogleDriveSource

    def respond(request):
        return httpx.Response(
            200,
            json={"id": "doc", "mimeType": "application/octet-stream", "parents": []},
        )

    source = GoogleDriveSource(httpx.MockTransport(respond))
    with pytest.raises(ApplicationError):
        source.read("token", "doc", ["root"])


def test_source_redirects_are_bounded_and_do_not_forward_tokens():
    import httpx
    from app.adapters.source_http import SourceHTTP

    seen = []

    def respond(request):
        seen.append((request.url.host, request.headers.get("authorization")))
        return httpx.Response(
            302, headers={"location": "https://example.sharepoint.com/download"}
        )

    with pytest.raises(ApplicationError):
        SourceHTTP(httpx.MockTransport(respond)).get(
            "https://graph.microsoft.com/v1.0/drives/d/items/i/content",
            "member",
            content=True,
        )
    assert seen[0][1] == "Bearer member"
    assert all(value is None for _, value in seen[1:])


def test_unsupported_binary_is_rejected():
    from app.adapters.parsing import parse_document

    with pytest.raises(ApplicationError):
        parse_document(b"not a PDF", "application/pdf")
    with pytest.raises(ApplicationError):
        parse_document(
            b"not a zip",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )


def test_docx_text_is_parsed_in_isolated_worker():
    import io
    import zipfile

    from app.adapters.parsing import parse_document

    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Purchases require approval.</w:t></w:r></w:p></w:body></w:document>',
        )
    result = parse_document(
        data.getvalue(),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert "Purchases require approval." in result


def test_switch_and_recovery_invitation_commit_atomically(instance):
    from app.db.models import Invitation, Workspace
    from app.models.connections import SwitchInput
    from sqlalchemy import event

    _, client, sessions = instance
    login(client, "admin")
    container = client.app.state.container
    principal = container.identity.authenticate(
        client.cookies["weaverag_session"], "", False
    )

    def reject_invitation(mapper, connection, target):
        raise RuntimeError("Simulated persistence failure")

    event.listen(Invitation, "before_insert", reject_invitation)
    try:
        with pytest.raises(RuntimeError):
            container.connections.switch(
                principal,
                SwitchInput(
                    source="google_drive",
                    organization="example.com",
                    admin_email="admin@example.com",
                ),
            )
    finally:
        event.remove(Invitation, "before_insert", reject_invitation)
    with sessions() as db:
        workspace = db.get(Workspace, "demo")
        assert workspace.source == "demo"
        assert workspace.generation == 1
    assert client.get("/api/v1/session").status_code == 200


def test_configured_roots_are_validated_as_readable_folders():
    import httpx
    from app.adapters.google_drive import GoogleDriveSource

    source = GoogleDriveSource(
        httpx.MockTransport(
            lambda request: httpx.Response(
                200, json={"id": "root", "mimeType": "text/plain"}
            )
        )
    )
    with pytest.raises(ApplicationError):
        source.validate_roots("admin-token", ["root"])
