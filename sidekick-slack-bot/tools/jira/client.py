"""Jira REST client using atlassian-python-api (Story 2.2, 3.3, 5.1)."""

from atlassian import Jira as AtlassianJira

from config.logging import audit_log, get_logger
from config.settings import JIRA_API_TOKEN, JIRA_BASE_URL, JIRA_PROJECT_KEY, JIRA_USER_EMAIL

logger = get_logger(__name__)


def _adf_from_plain_text(text: str) -> dict:
    """Build Jira ADF (Atlassian Document Format) from plain text."""
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {
                "type": "paragraph",
                "content": [{"type": "text", "text": text}],
            }
        ],
    }


def _sanitize_jql_query(raw: str) -> str:
    """Escape JQL special characters in user query."""
    if not raw or not isinstance(raw, str):
        return ""
    # Escape backslash, double quote, single quote per JQL
    s = raw.strip()
    s = s.replace("\\", "\\\\")
    s = s.replace('"', '\\"')
    s = s.replace("'", "\\'")
    return s[:500]


class JiraClient:
    """Jira client wrapping atlassian.jira.Jira for search, create, get, link."""

    def __init__(
        self,
        url: str | None = None,
        username: str | None = None,
        token: str | None = None,
        project_key: str | None = None,
    ):
        self._url = (url or JIRA_BASE_URL or "").strip().rstrip("/")
        self._username = username or JIRA_USER_EMAIL or ""
        self._token = token or JIRA_API_TOKEN or ""
        self.project_key = project_key or JIRA_PROJECT_KEY or "AIPO"
        self._jira: AtlassianJira | None = None

    def _get_jira(self) -> AtlassianJira:
        if self._jira is None:
            if not self._url or not self._username or not self._token:
                raise ValueError("Jira credentials not configured (JIRA_BASE_URL, JIRA_USER_EMAIL, JIRA_API_TOKEN)")
            self._jira = AtlassianJira(
                url=self._url,
                username=self._username,
                password=self._token,
                cloud=True,
            )
        return self._jira

    def search_initiatives(self, query: str, actor_id: str | None = None) -> list[dict]:
        """Search Jira initiatives by text. Returns list of {key, summary, status, url}."""
        if not query or not str(query).strip():
            return []
        jira = self._get_jira()
        sanitized = _sanitize_jql_query(str(query))
        jql = f'project = "{self.project_key}" AND issuetype = "Initiative"'
        if sanitized:
            jql += f' AND text ~ "{sanitized}"'
        jql += " ORDER BY rank"
        try:
            if jira.cloud:
                resp = jira.enhanced_jql(jql=jql, fields="key,summary,status", limit=20)
            else:
                resp = jira.jql(jql=jql, fields="key,summary,status", limit=20)
        except Exception:
            logger.exception("Jira search failed", query=query)
            audit_log(logger, "search", actor_id=actor_id, status="failed", message="Jira search raised")
            return []

        issues = []
        if isinstance(resp, dict):
            vals = resp.get("values") if jira.cloud else resp.get("issues", [])
            for item in vals or []:
                if not isinstance(item, dict):
                    continue
                key = item.get("key") or ""
                fields = item.get("fields") or {}
                summary = fields.get("summary") or ""
                status_obj = fields.get("status")
                status = status_obj.get("name", "") if isinstance(status_obj, dict) else ""
                url = f"{self._url}/browse/{key}" if self._url and key else ""
                issues.append({"key": key, "summary": summary, "status": status, "url": url})
        audit_log(logger, "search", actor_id=actor_id, status="completed", message=f"Found {len(issues)} initiatives")
        return issues

    def create_issue(
        self,
        summary: str,
        description: str,
        issuetype: str = "Initiative",
        labels: list[str] | None = None,
        custom_fields: dict | None = None,
        actor_id: str | None = None,
        reporter_account_id: str | None = None,
    ) -> dict:
        """Create Jira issue. Returns {key, url}."""
        jira = self._get_jira()
        desc_node = description if isinstance(description, dict) else _adf_from_plain_text(description)
        fields: dict = {
            "project": {"key": self.project_key},
            "issuetype": {"name": issuetype},
            "summary": summary,
            "description": desc_node,
        }
        if labels:
            fields["labels"] = labels
        if reporter_account_id:
            fields["reporter"] = {"accountId": reporter_account_id}
        if custom_fields:
            fields.update(custom_fields)

        try:
            resp = jira.create_issue(fields=fields)
        except Exception:
            logger.exception("Jira create_issue failed")
            audit_log(logger, "ticket_create", actor_id=actor_id, status="failed", message="Jira create raised")
            raise

        key = resp.get("key", "")
        url = f"{self._url}/browse/{key}" if self._url and key else ""
        audit_log(logger, "ticket_create", actor_id=actor_id, status="completed", message=f"Created {key}")
        return {"key": key, "url": url}

    def get_issue(self, issue_key: str, include_issuelinks: bool = False) -> dict | None:
        """Get issue by key. Returns full issue dict or None."""
        jira = self._get_jira()
        expand = "names,issuelinks" if include_issuelinks else "names"
        try:
            return jira.get_issue(issue_key, expand=expand)
        except Exception:
            logger.exception("Jira get_issue failed", issue_key=issue_key)
            return None

    def link_issues(
        self,
        from_key: str,
        to_key: str,
        link_type: str = "Relates",
        actor_id: str | None = None,
    ) -> None:
        """Create issue link between two issues."""
        jira = self._get_jira()
        data = {
            "type": {"name": link_type},
            "inwardIssue": {"key": from_key},
            "outwardIssue": {"key": to_key},
        }
        try:
            jira.create_issue_link(data=data)
        except Exception:
            logger.warning("Jira link_issues failed", from_key=from_key, to_key=to_key, exc_info=True)

    def get_create_metadata(
        self,
        project_keys: str,
        issuetype_names: str,
        actor_id: str | None = None,
    ) -> list[dict]:
        """Get create metadata for project/issuetype. Returns list of project dicts."""
        jira = self._get_jira()
        try:
            resp = jira.issue_createmeta(project=project_keys)
            if isinstance(resp, dict) and "projects" in resp:
                return resp.get("projects") or []
        except Exception:
            logger.warning("Jira createmeta failed", exc_info=True)
        return []

    def _build_custom_fields(
        self,
        projects: list[dict],
        cross_team_impact: str = "",
        tool_project_type: str = "",
        owning_team: str = "",
    ) -> dict:
        """Map extracted enums to Jira custom field IDs from createmeta."""
        result: dict = {}
        for proj in projects or []:
            itypes = proj.get("issuetypes") or []
            for it in itypes:
                if it.get("name") != "Initiative":
                    continue
                field_meta = it.get("fields") or {}
                for fid, meta in field_meta.items():
                    if not isinstance(meta, dict):
                        continue
                    name = (meta.get("name") or "").lower()
                    if "cross" in name and "team" in name and cross_team_impact:
                        result[fid] = {"value": cross_team_impact}
                    elif "tool" in name and "project" in name and tool_project_type:
                        result[fid] = {"value": tool_project_type}
                    elif "owning" in name and "team" in name and owning_team:
                        result[fid] = {"value": owning_team}
        return result

    def user_find_by_user_string(self, query: str, limit: int = 10) -> list[dict] | str:
        """Search Jira users by email/displayName. Delegates to atlassian Jira."""
        jira = self._get_jira()
        return jira.user_find_by_user_string(query=query, limit=limit)
