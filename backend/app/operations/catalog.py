"""Explicit development capability catalog."""

CATALOG = [
    {
        "id": "demo",
        "name": "Demo workspace",
        "eligible": True,
        "status": "development_only",
        "reason": "Synthetic documents and independent mock permission authority.",
    },
    {
        "id": "google_drive",
        "name": "Google Drive",
        "eligible": False,
        "status": "not_implemented",
        "reason": "Delegated OAuth and real-account permission tests required.",
    },
    {
        "id": "sharepoint",
        "name": "SharePoint Online",
        "eligible": False,
        "status": "not_implemented",
        "reason": "Delegated Graph content-read and revocation tests required.",
    },
]


def provider_statuses() -> list[dict[str, str]]:
    return [
        {
            "id": key,
            "name": name,
            "status": "not_configurable",
            "reason": "Real generation adapters and approved egress policy are a later milestone.",
        }
        for key, name in [("openai", "OpenAI"), ("anthropic", "Anthropic Claude")]
    ]


def model_profiles() -> list[dict]:
    return [
        {
            "id": "demo-extractive",
            "name": "Demo · Evidence excerpts",
            "provider": "demo",
            "development_only": True,
        }
    ]
