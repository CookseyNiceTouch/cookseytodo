# Trello MCP Server

An MCP (Model Context Protocol) server that exposes a single Trello board to AI assistants like Claude. Deploy it to [Sevalla](https://www.sevalla.com/) (or any host that runs Python) and connect Claude to read and edit your board.

## Features

- **Read** – board info, lists, cards, labels, checklists, comments, search
- **Write** – create/update/move/archive/delete cards, manage lists, checklists, labels, and comments
- Served over **Streamable HTTP** so it works as a remote MCP server
- Single-board scope configured via environment variable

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
| `TRELLO_API_KEY`  | Yes      | Trello Power-Up API key                        |
| `TRELLO_TOKEN`    | Yes      | Trello user token (read/write access)          |
| `TRELLO_BOARD_ID` | Yes      | ID of the board this server operates on        |
| `PORT`            | No       | HTTP port (default `8000`; Sevalla injects this) |

## Deploy to Sevalla

1. Push this repo to GitHub.
2. In the [Sevalla dashboard](https://app.sevalla.com/), create a new **Application** and connect your GitHub repo.
3. Set the three required environment variables (`TRELLO_API_KEY`, `TRELLO_TOKEN`, `TRELLO_BOARD_ID`). Sevalla injects `PORT` automatically.
4. Sevalla detects the `Procfile` and runs `web: python server.py`.
5. Once deployed, your server is live at `https://<your-app>.sevalla.run/mcp`.

## Connect to Claude

Each user supplies their own Trello credentials via request headers. This means multiple people can share one deployed server instance while accessing their own boards.

### Claude Desktop

Edit your `claude_desktop_config.json`:

- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`

Add the server with your personal Trello credentials:

```json
{
  "mcpServers": {
    "trello": {
      "url": "https://<your-app>.sevalla.app/mcp",
      "headers": {
        "X-Trello-Key": "your-api-key",
        "X-Trello-Token": "your-token",
        "X-Trello-Board": "your-board-id"
      }
    }
  }
}
```

Each person who uses the server puts their own values in their own config file -- no credentials are stored on the server.

Restart Claude Desktop. You should see the Trello tools available.

### Claude API

Use the MCP connector with the beta header `mcp-client-2025-11-20`, point it at your server URL, and include the three `X-Trello-*` headers in your connector configuration.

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
