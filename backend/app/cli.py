"""Operator-only provisioning: python -m app.cli provision --help."""

import argparse
import json

from app.config import Settings
from app.db.database import database
from app.db.oauth import SqlOAuthRepository
from app.db.workspaces import SqlWorkspaceRepository
from app.models.connections import SwitchInput
from app.models.workspaces import InviteInput
from app.operations.workspaces import WorkspaceOperations


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Provision a client workspace and its first administrator"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    provision = commands.add_parser("provision")
    provision.add_argument("--name", required=True)
    provision.add_argument(
        "--source", required=True, choices=["google_drive", "sharepoint"]
    )
    provision.add_argument(
        "--organization",
        required=True,
        help="Google Workspace domain or Microsoft tenant UUID",
    )
    provision.add_argument("--admin-email", required=True)
    provision.add_argument(
        "--directory-subject",
        help="Microsoft administrator object UUID; required for SharePoint",
    )
    recovery = commands.add_parser(
        "invite-admin",
        help="Issue a replacement admin invitation in an existing workspace",
    )
    recovery.add_argument("--workspace", required=True)
    recovery.add_argument("--admin-email", required=True)
    recovery.add_argument(
        "--directory-subject", help="Required Microsoft directory object UUID"
    )
    args = parser.parse_args()
    settings = Settings()
    engine, sessions = database(settings.database_url)
    try:
        store = SqlWorkspaceRepository(sessions)
        if args.command == "provision":
            request = SwitchInput(
                source=args.source,
                organization=args.organization,
                admin_email=args.admin_email,
                directory_subject=args.directory_subject,
            )
            workspace_id = store.provision(
                args.name, request.source, request.organization
            )
        else:
            workspace = SqlOAuthRepository(sessions, settings).workspace(args.workspace)
            request = SwitchInput(
                source=workspace.source,
                organization=workspace.organization,
                admin_email=args.admin_email,
                directory_subject=args.directory_subject,
            )
            workspace_id = workspace.id
        email = InviteInput(email=request.admin_email).email
        service = WorkspaceOperations(store, settings.public_origin)
        invitation = service.create_invitation(
            workspace_id, email, "admin", request.directory_subject
        )
        print(
            json.dumps(
                {"workspace_id": workspace_id, "admin_invitation": invitation.link},
                indent=2,
            )
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
