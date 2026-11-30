import asyncio
import base64
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import Any
from urllib.parse import urlparse

import httpx

from app.config import Settings, get_settings
from app.services.extraction import ExtractedDocument, extract_pst

SUPPORTED_SUFFIXES = {
    ".pdf",
    ".docx",
    ".txt",
    ".md",
    ".markdown",
    ".eml",
    ".csv",
    ".json",
    ".png",
    ".jpg",
    ".jpeg",
    ".tiff",
}


@dataclass(slots=True)
class SourceItem:
    uri: str
    name: str
    data: bytes
    mime_type: str | None = None
    extracted: ExtractedDocument | None = None


class Connector(ABC):
    kind: str

    @abstractmethod
    async def collect(self) -> list[SourceItem]: ...

    @classmethod
    @abstractmethod
    def configuration_status(cls, config: dict[str, Any], settings: Settings) -> dict[str, Any]: ...


class LocalConnector(Connector):
    kind = "local"

    def __init__(self, uri: str, config: dict[str, Any]) -> None:
        self.path = Path(uri)
        self.config = config

    @classmethod
    def configuration_status(cls, config: dict[str, Any], settings: Settings) -> dict[str, Any]:
        path = config.get("path") or config.get("uri")
        return {
            "configured": bool(path),
            "detail": "Local path is set" if path else "path is required",
        }

    def _collect(self) -> list[SourceItem]:
        if not self.path.exists():
            raise FileNotFoundError(f"Local source does not exist: {self.path}")
        candidates = (
            [self.path]
            if self.path.is_file()
            else [
                item
                for item in self.path.rglob("*")
                if item.is_file() and item.suffix.lower() in SUPPORTED_SUFFIXES
            ]
        )
        return [
            SourceItem(
                uri=item.resolve().as_uri(),
                name=item.name,
                data=item.read_bytes(),
            )
            for item in candidates
        ]

    async def collect(self) -> list[SourceItem]:
        return await asyncio.to_thread(self._collect)


class DownloadConnector(Connector):
    kind = "download"

    def __init__(self, uri: str, config: dict[str, Any]) -> None:
        self.uri = uri
        self.config = config

    @classmethod
    def configuration_status(cls, config: dict[str, Any], settings: Settings) -> dict[str, Any]:
        uri = str(config.get("url") or config.get("uri") or "")
        valid = urlparse(uri).scheme in {"http", "https"}
        return {
            "configured": valid,
            "detail": "HTTP URL is set" if valid else "valid url is required",
        }

    async def collect(self) -> list[SourceItem]:
        async with httpx.AsyncClient(follow_redirects=True, timeout=60) as client:
            response = await client.get(self.uri)
            response.raise_for_status()
            name = PurePath(urlparse(self.uri).path).name or "download"
            return [
                SourceItem(
                    self.uri,
                    name,
                    response.content,
                    response.headers.get("content-type", "").split(";")[0],
                )
            ]


class GitConnector(Connector):
    kind = "git"

    def __init__(self, uri: str, config: dict[str, Any], settings: Settings) -> None:
        self.uri = uri
        self.config = config
        self.settings = settings

    @classmethod
    def configuration_status(cls, config: dict[str, Any], settings: Settings) -> dict[str, Any]:
        uri = str(config.get("url") or config.get("uri") or "")
        return {
            "configured": bool(uri),
            "detail": "Git URL is set" if uri else "git url is required",
        }

    async def collect(self) -> list[SourceItem]:
        cache_root = Path(".connector-cache")
        await asyncio.to_thread(cache_root.mkdir, parents=True, exist_ok=True)
        destination = cache_root / str(abs(hash(self.uri)))
        if not destination.exists():
            environment = None
            token = (
                self.settings.github_token
                if "github.com" in self.uri
                else self.settings.gitlab_token
                if "gitlab" in self.uri
                else ""
            )
            if token:
                authenticated = self.uri.replace("https://", f"https://oauth2:{token}@")
                command = ["git", "clone", "--depth", "1", authenticated, str(destination)]
            else:
                command = ["git", "clone", "--depth", "1", self.uri, str(destination)]
            await asyncio.to_thread(
                subprocess.run, command, check=True, capture_output=True, text=True, env=environment
            )
        items: list[SourceItem] = []
        for item in destination.rglob("*"):
            if (
                item.is_file()
                and ".git" not in item.parts
                and item.suffix.lower() in SUPPORTED_SUFFIXES
            ):
                items.append(
                    SourceItem(item.as_uri(), str(item.relative_to(destination)), item.read_bytes())
                )
        return items


class MicrosoftGraphConnector(Connector):
    def __init__(self, kind: str, config: dict[str, Any], settings: Settings) -> None:
        self.kind = kind
        self.config = config
        self.settings = settings

    @classmethod
    def configuration_status(cls, config: dict[str, Any], settings: Settings) -> dict[str, Any]:
        if settings.microsoft_access_token:
            return {"configured": True, "detail": "Microsoft Graph access token is set"}
        configured = all(
            [
                settings.microsoft_tenant_id,
                settings.microsoft_client_id,
                settings.microsoft_client_secret,
            ]
        )
        return {
            "configured": configured,
            "detail": (
                "OAuth client credentials are set"
                if configured
                else "MICROSOFT_ACCESS_TOKEN or tenant/client/secret are required"
            ),
        }

    async def _token(self, client: httpx.AsyncClient) -> str:
        if self.settings.microsoft_access_token:
            return self.settings.microsoft_access_token
        if not all(
            [
                self.settings.microsoft_tenant_id,
                self.settings.microsoft_client_id,
                self.settings.microsoft_client_secret,
            ]
        ):
            raise RuntimeError("Microsoft Graph is not configured")
        response = await client.post(
            "https://login.microsoftonline.com/"
            f"{self.settings.microsoft_tenant_id}/oauth2/v2.0/token",
            data={
                "client_id": self.settings.microsoft_client_id,
                "client_secret": self.settings.microsoft_client_secret,
                "grant_type": "client_credentials",
                "scope": "https://graph.microsoft.com/.default",
            },
        )
        response.raise_for_status()
        return response.json()["access_token"]

    async def _graph(self, client: httpx.AsyncClient, path: str) -> dict[str, Any]:
        token = await self._token(client)
        response = await client.get(
            f"https://graph.microsoft.com/v1.0{path}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=60,
        )
        response.raise_for_status()
        return response.json()

    async def collect(self) -> list[SourceItem]:
        user_id = str(self.config.get("user_id") or "me")
        if user_id == "me" and not self.settings.microsoft_access_token:
            raise RuntimeError(
                "Microsoft client-credentials authentication requires config.user_id"
            )
        base = "/me" if user_id == "me" else f"/users/{user_id}"
        async with httpx.AsyncClient() as client:
            if self.kind == "onedrive":
                payload = await self._graph(client, f"{base}/drive/root/children")
                items = []
                for entry in payload.get("value", []):
                    if (
                        "file" not in entry
                        or Path(entry["name"]).suffix.lower() not in SUPPORTED_SUFFIXES
                    ):
                        continue
                    download = await self._graph(
                        client,
                        f"{base}/drive/items/{entry['id']}?$select=@microsoft.graph.downloadUrl",
                    )
                    download_url = download.get("@microsoft.graph.downloadUrl")
                    response = await client.get(download_url, timeout=90)
                    response.raise_for_status()
                    items.append(
                        SourceItem(
                            entry.get("webUrl") or entry["id"],
                            entry["name"],
                            response.content,
                            entry.get("file", {}).get("mimeType"),
                        )
                    )
                return items
            if self.kind == "outlook_mail":
                payload = await self._graph(
                    client,
                    f"{base}/messages?$select=id,subject,body,from,toRecipients,"
                    "receivedDateTime,hasAttachments&$top=200",
                )
                items = []
                for message in payload.get("value", []):
                    body = message.get("body", {}).get("content", "")
                    attachment_names: list[str] = []
                    attachment_data: list[bytes] = []
                    if message.get("hasAttachments"):
                        attachments = await self._graph(
                            client, f"{base}/messages/{message['id']}/attachments"
                        )
                        for attachment in attachments.get("value", []):
                            if encoded_data := attachment.get("contentBytes"):
                                attachment_names.append(attachment.get("name") or "attachment")
                                attachment_data.append(base64.b64decode(encoded_data))
                    extracted = ExtractedDocument(
                        title=message.get("subject") or message["id"],
                        text=body,
                        mime_type="text/html",
                        attachments=attachment_data,
                        attachment_names=attachment_names,
                        metadata={
                            "from": str(message.get("from") or {}),
                            "date": str(message.get("receivedDateTime") or ""),
                            "to": str(message.get("toRecipients") or []),
                        },
                    )
                    items.append(
                        SourceItem(
                            f"outlook:mail:{message['id']}",
                            f"{message.get('subject') or message['id']}.html",
                            b"",
                            "text/html",
                            extracted=extracted,
                        )
                    )
                return items
            if self.kind == "outlook_calendar":
                payload = await self._graph(
                    client,
                    f"{base}/calendar/events?$select=id,subject,body,start,end,"
                    "attendees,hasAttachments&$top=200",
                )
                items = []
                for event in payload.get("value", []):
                    text = (
                        f"Subject: {event.get('subject', '')}\n"
                        f"Start: {event.get('start', {})}\nEnd: {event.get('end', {})}\n\n"
                        f"{event.get('body', {}).get('content', '')}\n"
                        f"Attendees: {event.get('attendees', [])}"
                    )
                    attachment_names = []
                    attachment_data = []
                    if event.get("hasAttachments"):
                        attachments = await self._graph(
                            client, f"{base}/calendar/events/{event['id']}/attachments"
                        )
                        for attachment in attachments.get("value", []):
                            if encoded_data := attachment.get("contentBytes"):
                                attachment_names.append(attachment.get("name") or "attachment")
                                attachment_data.append(base64.b64decode(encoded_data))
                    items.append(
                        SourceItem(
                            f"outlook:calendar:{event['id']}",
                            f"{event.get('subject') or event['id']}.txt",
                            b"",
                            "text/plain",
                            extracted=ExtractedDocument(
                                title=event.get("subject") or event["id"],
                                text=text,
                                mime_type="text/plain",
                                attachments=attachment_data,
                                attachment_names=attachment_names,
                            ),
                        )
                    )
                return items
            raise ValueError(f"Unsupported Microsoft connector: {self.kind}")


class OneDriveConnector(MicrosoftGraphConnector):
    kind = "onedrive"

    def __init__(self, uri: str, config: dict[str, Any], settings: Settings) -> None:
        super().__init__(self.kind, config, settings)


class OutlookMailConnector(MicrosoftGraphConnector):
    kind = "outlook_mail"

    def __init__(self, uri: str, config: dict[str, Any], settings: Settings) -> None:
        super().__init__(self.kind, config, settings)


class OutlookCalendarConnector(MicrosoftGraphConnector):
    kind = "outlook_calendar"

    def __init__(self, uri: str, config: dict[str, Any], settings: Settings) -> None:
        super().__init__(self.kind, config, settings)


class PSTConnector(Connector):
    kind = "pst"

    def __init__(self, uri: str, config: dict[str, Any]) -> None:
        self.uri = uri

    @classmethod
    def configuration_status(cls, config: dict[str, Any], settings: Settings) -> dict[str, Any]:
        try:
            import pypff  # noqa: F401

            return {"configured": bool(config.get("path") or config.get("uri"))}
        except ImportError:
            return {"configured": False, "detail": "libpff-python is not installed"}

    async def collect(self) -> list[SourceItem]:
        base_uri = await asyncio.to_thread(lambda: Path(self.uri).resolve().as_uri())
        extracted = await asyncio.to_thread(extract_pst, self.uri)
        return [
            SourceItem(
                uri=f"{base_uri}#{index}",
                name=f"{document.title}.pst-message",
                data=b"",
                extracted=document,
            )
            for index, document in enumerate(extracted)
        ]


CONNECTOR_TYPES: dict[str, type[Connector]] = {
    "local": LocalConnector,
    "file": LocalConnector,
    "directory": LocalConnector,
    "download": DownloadConnector,
    "git": GitConnector,
    "github": GitConnector,
    "gitlab": GitConnector,
    "onedrive": OneDriveConnector,
    "outlook_mail": OutlookMailConnector,
    "outlook_calendar": OutlookCalendarConnector,
    "email": OutlookMailConnector,
    "pst": PSTConnector,
}


def connector_for(kind: str, uri: str, config: dict[str, Any]) -> Connector:
    normalized = kind.lower()
    connector_type = CONNECTOR_TYPES.get(normalized)
    if connector_type is None:
        supported = ", ".join(sorted(CONNECTOR_TYPES))
        raise ValueError(f"Unsupported connector '{kind}'. Supported: {supported}")
    settings = get_settings()
    if connector_type in {
        GitConnector,
        OneDriveConnector,
        OutlookMailConnector,
        OutlookCalendarConnector,
    }:
        return connector_type(uri, config, settings)
    return connector_type(uri, config)


def connector_statuses() -> dict[str, dict[str, Any]]:
    settings = get_settings()
    return {
        kind: connector_type.configuration_status({}, settings)
        for kind, connector_type in CONNECTOR_TYPES.items()
    }
