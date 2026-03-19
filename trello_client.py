from __future__ import annotations

import httpx

BASE_URL = "https://api.trello.com/1"


class TrelloClient:
    """Async wrapper around the Trello REST API, scoped to a single board."""

    def __init__(self, api_key: str, token: str, board_id: str) -> None:
        self.board_id = board_id
        self._auth = {"key": api_key, "token": token}
        self._http = httpx.AsyncClient(base_url=BASE_URL, timeout=30.0)

    async def close(self) -> None:
        await self._http.aclose()

    # -- helpers ---------------------------------------------------------------

    async def _get(self, path: str, params: dict | None = None) -> dict | list:
        params = {**(params or {}), **self._auth}
        resp = await self._http.get(path, params=params)
        resp.raise_for_status()
        return resp.json()

    async def _post(self, path: str, params: dict | None = None) -> dict:
        params = {**(params or {}), **self._auth}
        resp = await self._http.post(path, params=params)
        resp.raise_for_status()
        return resp.json()

    async def _put(self, path: str, params: dict | None = None) -> dict:
        params = {**(params or {}), **self._auth}
        resp = await self._http.put(path, params=params)
        resp.raise_for_status()
        return resp.json()

    async def _delete(self, path: str, params: dict | None = None) -> dict | str:
        params = {**(params or {}), **self._auth}
        resp = await self._http.delete(path, params=params)
        resp.raise_for_status()
        try:
            return resp.json()
        except Exception:
            return resp.text

    # -- board -----------------------------------------------------------------

    async def get_board(self) -> dict:
        return await self._get(
            f"/boards/{self.board_id}",
            {"fields": "name,desc,url,shortUrl,dateLastActivity,memberships"},
        )

    async def get_labels(self) -> list:
        return await self._get(f"/boards/{self.board_id}/labels")

    # -- lists -----------------------------------------------------------------

    async def get_lists(self, filter: str = "open") -> list:
        return await self._get(
            f"/boards/{self.board_id}/lists", {"filter": filter}
        )

    async def create_list(self, name: str, pos: str = "bottom") -> dict:
        return await self._post(
            "/lists", {"name": name, "idBoard": self.board_id, "pos": pos}
        )

    async def archive_list(self, list_id: str) -> dict:
        return await self._put(f"/lists/{list_id}/closed", {"value": "true"})

    # -- cards -----------------------------------------------------------------

    async def get_cards_on_board(self) -> list:
        return await self._get(
            f"/boards/{self.board_id}/cards",
            {"fields": "name,desc,due,dueComplete,idList,labels,shortUrl,closed,pos,dateLastActivity"},
        )

    async def get_cards_in_list(self, list_id: str) -> list:
        return await self._get(
            f"/lists/{list_id}/cards",
            {"fields": "name,desc,due,dueComplete,labels,shortUrl,closed,pos,dateLastActivity"},
        )

    async def get_card(self, card_id: str) -> dict:
        return await self._get(
            f"/cards/{card_id}",
            {
                "fields": "name,desc,due,dueComplete,idList,idBoard,labels,shortUrl,closed,pos,dateLastActivity",
                "checklists": "all",
                "actions": "commentCard",
                "actions_limit": "10",
            },
        )

    async def create_card(
        self,
        list_id: str,
        name: str,
        desc: str | None = None,
        due: str | None = None,
        label_ids: list[str] | None = None,
        pos: str | None = None,
    ) -> dict:
        params: dict = {"idList": list_id, "name": name}
        if desc is not None:
            params["desc"] = desc
        if due is not None:
            params["due"] = due
        if label_ids:
            params["idLabels"] = ",".join(label_ids)
        if pos is not None:
            params["pos"] = pos
        return await self._post("/cards", params)

    async def update_card(self, card_id: str, **fields: str | bool) -> dict:
        params: dict = {}
        field_map = {
            "name": "name",
            "desc": "desc",
            "due": "due",
            "due_complete": "dueComplete",
            "closed": "closed",
            "id_list": "idList",
            "pos": "pos",
        }
        for key, val in fields.items():
            api_key = field_map.get(key, key)
            if val is not None:
                params[api_key] = str(val).lower() if isinstance(val, bool) else val
        return await self._put(f"/cards/{card_id}", params)

    async def move_card(
        self, card_id: str, list_id: str, pos: str | None = None
    ) -> dict:
        params: dict = {"idList": list_id}
        if pos is not None:
            params["pos"] = pos
        return await self._put(f"/cards/{card_id}", params)

    async def archive_card(self, card_id: str) -> dict:
        return await self._put(f"/cards/{card_id}", {"closed": "true"})

    async def delete_card(self, card_id: str) -> dict | str:
        return await self._delete(f"/cards/{card_id}")

    # -- comments --------------------------------------------------------------

    async def add_comment(self, card_id: str, text: str) -> dict:
        return await self._post(
            f"/cards/{card_id}/actions/comments", {"text": text}
        )

    # -- labels ----------------------------------------------------------------

    async def add_label_to_card(self, card_id: str, label_id: str) -> dict:
        return await self._post(
            f"/cards/{card_id}/idLabels", {"value": label_id}
        )

    async def remove_label_from_card(self, card_id: str, label_id: str) -> dict | str:
        return await self._delete(f"/cards/{card_id}/idLabels/{label_id}")

    # -- checklists ------------------------------------------------------------

    async def get_checklists(self, card_id: str) -> list:
        return await self._get(f"/cards/{card_id}/checklists")

    async def create_checklist(self, card_id: str, name: str) -> dict:
        return await self._post("/checklists", {"idCard": card_id, "name": name})

    async def add_checklist_item(
        self,
        checklist_id: str,
        name: str,
        checked: bool = False,
    ) -> dict:
        return await self._post(
            f"/checklists/{checklist_id}/checkItems",
            {"name": name, "checked": str(checked).lower()},
        )

    async def update_checklist_item(
        self,
        card_id: str,
        checkitem_id: str,
        state: str | None = None,
        name: str | None = None,
    ) -> dict:
        params: dict = {}
        if state is not None:
            params["state"] = state  # "complete" or "incomplete"
        if name is not None:
            params["name"] = name
        return await self._put(
            f"/cards/{card_id}/checkItem/{checkitem_id}", params
        )

    # -- search ----------------------------------------------------------------

    async def search_cards(self, query: str) -> list:
        result = await self._get(
            "/search",
            {
                "query": query,
                "idBoards": self.board_id,
                "modelTypes": "cards",
                "cards_limit": "20",
            },
        )
        return result.get("cards", []) if isinstance(result, dict) else []
