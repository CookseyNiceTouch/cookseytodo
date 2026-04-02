from __future__ import annotations

import contextvars
import json
import os
import re
from typing import Any

import uvicorn
from mcp.server.fastmcp import FastMCP

from trello_client import TrelloClient

# Single-user fallbacks (backward compat for /mcp when TRELLO_USERS is unset)
_ENV_KEY = os.environ.get("TRELLO_API_KEY", "")
_ENV_TOKEN = os.environ.get("TRELLO_TOKEN", "")
_ENV_BOARD = os.environ.get("TRELLO_BOARD_ID", "")
PORT = int(os.environ.get("PORT", "8000"))

# Multi-user registry: slug -> {"key", "token", "board"}
_USERS: dict[str, dict[str, str]] = {}
_raw = os.environ.get("TRELLO_USERS", "")
if _raw:
    _USERS = json.loads(_raw)

_ctx_key: contextvars.ContextVar[str] = contextvars.ContextVar("trello_key")
_ctx_token: contextvars.ContextVar[str] = contextvars.ContextVar("trello_token")
_ctx_board: contextvars.ContextVar[str] = contextvars.ContextVar("trello_board")

_SLUG_RE = re.compile(r"^/b/([^/]+)(/mcp.*)$")


class SlugRoutingMiddleware:
    """ASGI middleware that extracts a user slug from the URL path, looks up
    credentials in TRELLO_USERS, sets contextvars, and rewrites the path so
    the downstream MCP app sees /mcp.

    Supports two URL patterns:
        /b/{slug}/mcp  -- multi-user (credentials from TRELLO_USERS)
        /mcp           -- single-user fallback (credentials from env vars)
    """

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        path: str = scope.get("path", "")
        match = _SLUG_RE.match(path)

        if match:
            slug = match.group(1)
            remainder = match.group(2)
            creds = _USERS.get(slug)
            if creds is None:
                await _send_404(send, f"Unknown user slug: {slug}")
                return
            key, token, board = creds["key"], creds["token"], creds["board"]
            scope = dict(scope, path=remainder, raw_path=remainder.encode())
        else:
            key, token, board = _ENV_KEY, _ENV_TOKEN, _ENV_BOARD

        t_key = _ctx_key.set(key)
        t_token = _ctx_token.set(token)
        t_board = _ctx_board.set(board)
        try:
            await self.app(scope, receive, send)
        finally:
            _ctx_key.reset(t_key)
            _ctx_token.reset(t_token)
            _ctx_board.reset(t_board)


async def _send_404(send: Any, message: str) -> None:
    body = json.dumps({"error": message}).encode()
    await send({
        "type": "http.response.start",
        "status": 404,
        "headers": [(b"content-type", b"application/json")],
    })
    await send({"type": "http.response.body", "body": body})


mcp = FastMCP(
    "Trello Board MCP",
    instructions=(
        "This server provides tools to read and edit a single Trello board. "
        "Use the read tools to understand the board structure (lists, cards, "
        "labels, checklists) and the write tools to create, update, move, "
        "archive, or delete cards, lists, and checklist items."
    ),
    host="0.0.0.0",
    port=PORT,
)


def _get_client() -> TrelloClient:
    """Return a TrelloClient built from the current request's credentials."""
    key = _ctx_key.get("")
    token = _ctx_token.get("")
    board = _ctx_board.get("")
    if not all([key, token, board]):
        raise RuntimeError(
            "Trello credentials missing. Use a /b/{slug}/mcp URL with "
            "TRELLO_USERS configured, or set TRELLO_API_KEY, TRELLO_TOKEN, "
            "and TRELLO_BOARD_ID environment variables for /mcp."
        )
    return TrelloClient(key, token, board)


def _fmt(obj: dict | list | str) -> str:
    """Return a compact JSON string for tool responses."""
    if isinstance(obj, str):
        return obj
    return json.dumps(obj, indent=2, default=str)


# =============================================================================
#  READ TOOLS
# =============================================================================


@mcp.tool()
async def get_board() -> str:
    """Get high-level information about the board (name, description, URL)."""
    return _fmt(await _get_client().get_board())


@mcp.tool()
async def get_lists() -> str:
    """Get all open lists on the board with their IDs, names, and positions."""
    return _fmt(await _get_client().get_lists())


@mcp.tool()
async def get_cards_in_list(list_id: str) -> str:
    """Get all cards in a specific list.

    Args:
        list_id: The Trello ID of the list.
    """
    return _fmt(await _get_client().get_cards_in_list(list_id))


@mcp.tool()
async def get_all_cards() -> str:
    """Get every card on the board across all lists."""
    return _fmt(await _get_client().get_cards_on_board())


@mcp.tool()
async def get_card(card_id: str) -> str:
    """Get full details for a single card including checklists and recent comments.

    Args:
        card_id: The Trello ID of the card.
    """
    return _fmt(await _get_client().get_card(card_id))


@mcp.tool()
async def get_labels() -> str:
    """Get all labels defined on the board."""
    return _fmt(await _get_client().get_labels())


@mcp.tool()
async def get_checklists(card_id: str) -> str:
    """Get all checklists and their items for a card.

    Args:
        card_id: The Trello ID of the card.
    """
    return _fmt(await _get_client().get_checklists(card_id))


@mcp.tool()
async def search_cards(query: str) -> str:
    """Search for cards on the board by keyword.

    Args:
        query: The search query string.
    """
    return _fmt(await _get_client().search_cards(query))


# =============================================================================
#  WRITE TOOLS
# =============================================================================


@mcp.tool()
async def create_card(
    list_id: str,
    name: str,
    desc: str | None = None,
    due: str | None = None,
    label_ids: list[str] | None = None,
    pos: str | None = None,
) -> str:
    """Create a new card in a list.

    Args:
        list_id: The Trello ID of the target list.
        name: The card title.
        desc: Optional card description (supports Markdown).
        due: Optional due date in ISO 8601 format.
        label_ids: Optional list of label IDs to attach.
        pos: Optional position ("top", "bottom", or a positive number).
    """
    return _fmt(
        await _get_client().create_card(list_id, name, desc, due, label_ids, pos)
    )


@mcp.tool()
async def update_card(
    card_id: str,
    name: str | None = None,
    desc: str | None = None,
    due: str | None = None,
    due_complete: bool | None = None,
    closed: bool | None = None,
) -> str:
    """Update fields on an existing card.

    Args:
        card_id: The Trello ID of the card.
        name: New card title.
        desc: New description.
        due: New due date in ISO 8601 format, or empty string to remove.
        due_complete: Whether the due date is marked complete.
        closed: Set True to archive the card.
    """
    fields: dict = {}
    if name is not None:
        fields["name"] = name
    if desc is not None:
        fields["desc"] = desc
    if due is not None:
        fields["due"] = due
    if due_complete is not None:
        fields["due_complete"] = due_complete
    if closed is not None:
        fields["closed"] = closed
    return _fmt(await _get_client().update_card(card_id, **fields))


@mcp.tool()
async def move_card(
    card_id: str, list_id: str, pos: str | None = None
) -> str:
    """Move a card to a different list.

    Args:
        card_id: The Trello ID of the card.
        list_id: The Trello ID of the destination list.
        pos: Optional position in the new list ("top", "bottom", or number).
    """
    return _fmt(await _get_client().move_card(card_id, list_id, pos))


@mcp.tool()
async def archive_card(card_id: str) -> str:
    """Archive (close) a card.

    Args:
        card_id: The Trello ID of the card.
    """
    return _fmt(await _get_client().archive_card(card_id))


@mcp.tool()
async def delete_card(card_id: str) -> str:
    """Permanently delete a card. This cannot be undone.

    Args:
        card_id: The Trello ID of the card.
    """
    return _fmt(await _get_client().delete_card(card_id))


@mcp.tool()
async def add_comment(card_id: str, text: str) -> str:
    """Add a comment to a card.

    Args:
        card_id: The Trello ID of the card.
        text: The comment text.
    """
    return _fmt(await _get_client().add_comment(card_id, text))


@mcp.tool()
async def add_label_to_card(card_id: str, label_id: str) -> str:
    """Attach a label to a card.

    Args:
        card_id: The Trello ID of the card.
        label_id: The Trello ID of the label.
    """
    return _fmt(await _get_client().add_label_to_card(card_id, label_id))


@mcp.tool()
async def remove_label_from_card(card_id: str, label_id: str) -> str:
    """Remove a label from a card.

    Args:
        card_id: The Trello ID of the card.
        label_id: The Trello ID of the label.
    """
    return _fmt(await _get_client().remove_label_from_card(card_id, label_id))


@mcp.tool()
async def create_list(name: str, pos: str = "bottom") -> str:
    """Create a new list on the board.

    Args:
        name: The list name.
        pos: Position ("top", "bottom", or a positive number).
    """
    return _fmt(await _get_client().create_list(name, pos))


@mcp.tool()
async def archive_list(list_id: str) -> str:
    """Archive a list.

    Args:
        list_id: The Trello ID of the list.
    """
    return _fmt(await _get_client().archive_list(list_id))


@mcp.tool()
async def create_checklist(card_id: str, name: str) -> str:
    """Create a new checklist on a card.

    Args:
        card_id: The Trello ID of the card.
        name: The checklist name.
    """
    return _fmt(await _get_client().create_checklist(card_id, name))


@mcp.tool()
async def add_checklist_item(
    checklist_id: str, name: str, checked: bool = False
) -> str:
    """Add an item to a checklist.

    Args:
        checklist_id: The Trello ID of the checklist.
        name: The item text.
        checked: Whether the item starts as checked (default False).
    """
    return _fmt(
        await _get_client().add_checklist_item(checklist_id, name, checked)
    )


@mcp.tool()
async def update_checklist_item(
    card_id: str,
    checkitem_id: str,
    state: str | None = None,
    name: str | None = None,
) -> str:
    """Update a checklist item (toggle completion or rename).

    Args:
        card_id: The Trello ID of the card containing the checklist.
        checkitem_id: The Trello ID of the check item.
        state: Set to "complete" or "incomplete".
        name: New name for the check item.
    """
    return _fmt(
        await _get_client().update_checklist_item(
            card_id, checkitem_id, state, name
        )
    )


# =============================================================================
#  ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    app = mcp.streamable_http_app()
    app = SlugRoutingMiddleware(app)
    uvicorn.run(app, host="0.0.0.0", port=PORT)
