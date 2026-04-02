# Trello MCP Server

An MCP (Model Context Protocol) server that exposes Trello boards to AI assistants like Claude. Deploy it once to [Sevalla](https://www.sevalla.com/) (or any host that runs Python) and give each user/board their own URL.

## Features

- **Read** – board info, lists, cards, labels, checklists, comments, search
- **Write** – create/update/move/archive/delete cards, manage lists, checklists, labels, and comments
- Served over **Streamable HTTP** so it works as a remote MCP server
- **Multi-user / multi-board** – each user gets a unique URL (`/b/{slug}/mcp`) with their own Trello credentials

## Prerequisites

- Python 3.10+
- A Trello account
- A Trello API key and token (see below)

## Getting Trello Credentials

1. Go to <https://trello.com/power-ups/admin> and create a Power-Up (or use an existing one).
2. Open the Power-Up, navigate to the **API Key** tab, and click **Generate a new API Key**.
3. On the same page, click the **Token** hyperlink next to the key. Authorize the app and copy the token.
4. Find your board ID. Open your board in a browser – the URL looks like `https://trello.com/b/{shortId}/board-name`. You can resolve the full ID by calling:

```bash
curl "https://api.trello.com/1/members/me/boards?fields=name,id&key=YOUR_KEY&token=YOUR_TOKEN"
```

## Local Development

```bash
# Clone the repo
git clone <your-repo-url>
cd cookseytodo

# Create a virtualenv and install deps
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux
pip install -r requirements.txt

# Create .env from the template and fill in your values
cp .env.example .env

# Run the server
python server.py
```

The server starts on `http://localhost:8000/mcp` by default. You can change the port via the `PORT` environment variable.

### Quick smoke test

```bash
curl http://localhost:8000/mcp
```

You should get an MCP protocol response (or a 405 – that's fine, it confirms the server is listening).

## Environment Variables

| Variable          | Required | Description                                    |
| ----------------- | -------- | ---------------------------------------------- |
| `TRELLO_USERS`    | No*      | JSON mapping of slug to credentials (see below) |
| `TRELLO_API_KEY`  | No*      | Single-user fallback: Trello API key           |
| `TRELLO_TOKEN`    | No*      | Single-user fallback: Trello user token        |
| `TRELLO_BOARD_ID` | No*      | Single-user fallback: board ID                 |
| `PORT`            | No       | HTTP port (default `8000`; Sevalla injects this) |

\* Set **either** `TRELLO_USERS` (multi-user) **or** the three single-user env vars. If both are set, slug URLs use `TRELLO_USERS` and `/mcp` uses the single-user vars.

### `TRELLO_USERS` format

A single JSON string where each key is a URL slug and each value contains the Trello credentials for that user/board:

```json
{
  "matt-work": { "key": "abc123", "token": "tok_abc", "board": "board_id_1" },
  "matt-home": { "key": "abc123", "token": "tok_abc", "board": "board_id_2" },
  "wife":      { "key": "def456", "token": "tok_def", "board": "board_id_3" }
}
```

The same API key/token can be reused across slugs (for multiple boards on one account), or different credentials entirely (for different Trello accounts).

## Deploy to Sevalla

1. Push this repo to GitHub.
2. In the [Sevalla dashboard](https://app.sevalla.com/), create a new **Application** and connect your GitHub repo.
3. Set the `TRELLO_USERS` environment variable with your JSON config. Sevalla injects `PORT` automatically.
4. Sevalla detects the `Procfile` and runs `web: python server.py`.
5. Once deployed, each user's MCP endpoint is live at `https://<your-app>.sevalla.app/b/{slug}/mcp`.

## Connect to Claude

Each user/board combo gets its own URL. No custom headers or JSON config files needed -- just a URL.

### Claude Desktop / URL connector

Add the server as a remote MCP connection using the URL for your slug:

```
https://<your-app>.sevalla.app/b/matt-work/mcp
```

For multiple boards, add multiple connections:

```
https://<your-app>.sevalla.app/b/matt-work/mcp
https://<your-app>.sevalla.app/b/matt-home/mcp
```

### Single-user fallback

If `TRELLO_USERS` is not set and you have the three single-user env vars configured, the original `/mcp` endpoint still works:

```
https://<your-app>.sevalla.app/mcp
```

## Available Tools

### Read

| Tool               | Description                                       |
| ------------------ | ------------------------------------------------- |
| `get_board`        | Board name, description, and URL                  |
| `get_lists`        | All open lists on the board                       |
| `get_cards_in_list`| Cards in a specific list                          |
| `get_all_cards`    | Every card on the board                           |
| `get_card`         | Full detail for one card (checklists, comments)   |
| `get_labels`       | All labels on the board                           |
| `get_checklists`   | Checklists and items for a card                   |
| `search_cards`     | Search cards by keyword                           |

### Write

| Tool                    | Description                              |
| ----------------------- | ---------------------------------------- |
| `create_card`           | Create a card in a list                  |
| `update_card`           | Edit card fields                         |
| `move_card`             | Move a card to a different list          |
| `archive_card`          | Archive a card                           |
| `delete_card`           | Permanently delete a card                |
| `add_comment`           | Add a comment to a card                  |
| `add_label_to_card`     | Attach a label to a card                 |
| `remove_label_from_card`| Remove a label from a card               |
| `create_list`           | Create a new list on the board           |
| `archive_list`          | Archive a list                           |
| `create_checklist`      | Add a checklist to a card                |
| `add_checklist_item`    | Add an item to a checklist               |
| `update_checklist_item` | Toggle or rename a checklist item        |

## License

MIT
