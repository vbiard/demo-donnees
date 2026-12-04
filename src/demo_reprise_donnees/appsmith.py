"""Install the Appsmith application on a running Appsmith instance.

Steps: create the administrator account on a fresh instance, close public
signup, import the application export, connect it to PostgreSQL with the
cafe_app role, publish it and make it public. An existing application with the
same name is updated in place, so its address does not change.
"""

import argparse
import http.cookiejar
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from demo_reprise_donnees.config import APP_ROLE, PROJECT_DIR, app_role_password

APP_FILE = PROJECT_DIR / "appsmith" / "ventes-du-cafe.json"
SAMPLE_APPLICATION = "My first application"
DATASOURCE_HOST = "db"  # PostgreSQL service name in docker-compose.yml


class Appsmith:
    def __init__(self, url: str):
        self.url = url.rstrip("/")
        jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), _NoRedirect)
        self.headers = {"X-Requested-By": "Appsmith", "Origin": self.url}

    def request(self, method: str, path: str, body: bytes | None = None, content_type: str | None = None):
        headers = dict(self.headers)
        if content_type:
            headers["Content-Type"] = content_type
        req = urllib.request.Request(self.url + path, data=body, method=method, headers=headers)
        try:
            with self.opener.open(req) as response:
                return response.status, response.headers, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.headers, error.read()

    def api(self, method: str, path: str, payload=None):
        body = json.dumps(payload).encode() if payload is not None else None
        status, _, raw = self.request(method, path, body, "application/json" if body else None)
        data = json.loads(raw or b"{}")
        if not data.get("responseMeta", {}).get("success"):
            raise RuntimeError(f"{method} {path} failed ({status}): {raw[:300]!r}")
        return data["data"]

    def form(self, path: str, fields: dict) -> tuple[int, str]:
        body = urllib.parse.urlencode(fields).encode()
        status, headers, _ = self.request("POST", path, body, "application/x-www-form-urlencoded")
        return status, headers.get("Location", "")

    def wait_until_ready(self, timeout: int = 300) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                status, _, _ = self.request("GET", "/api/v1/health")
                if status == 200:
                    return
            except urllib.error.URLError:
                pass
            time.sleep(5)
        raise RuntimeError(f"Appsmith is not reachable at {self.url}")

    def login(self, email: str, password: str) -> None:
        fields = {"name": "Admin", "email": email, "password": password,
                  "allowCollectingAnonymousData": "false", "signupForNewsletter": "false"}
        # Creates the administrator on a fresh instance; refused once it exists.
        self.form("/api/v1/users/super", fields)
        _, location = self.form("/api/v1/login", {"username": email, "password": password})
        if "error" in location:
            raise RuntimeError("Appsmith login failed: check APPSMITH_ADMIN_EMAIL and APPSMITH_ADMIN_PASSWORD")

    def import_application(self, workspace_id: str, export: bytes, application_id: str | None = None) -> dict:
        """Import an export; with application_id, update that application in place."""
        boundary = uuid.uuid4().hex
        body = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"app.json\"\r\n"
            "Content-Type: application/json\r\n\r\n"
        ).encode() + export + f"\r\n--{boundary}--\r\n".encode()
        query = f"?applicationId={application_id}" if application_id else ""
        status, _, raw = self.request("POST", f"/api/v1/applications/import/{workspace_id}{query}", body,
                                      f"multipart/form-data; boundary={boundary}")
        data = json.loads(raw)
        if not data.get("responseMeta", {}).get("success"):
            raise RuntimeError(f"import failed ({status}): {raw[:300]!r}")
        return data["data"]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

    def http_error_302(self, req, fp, code, msg, headers):
        return fp


def install(url: str, app_file=APP_FILE) -> str:
    """Install or update the application; return the path of its home page."""
    client = Appsmith(url)
    client.wait_until_ready()
    client.login(os.environ["APPSMITH_ADMIN_EMAIL"], os.environ["APPSMITH_ADMIN_PASSWORD"])
    # Only the administrator can sign in; visitors use the public application.
    client.api("PUT", "/api/v1/tenants", {"isSignupDisabled": True})

    workspace_id = client.api("GET", "/api/v1/workspaces/home")[0]["id"]
    export = app_file.read_bytes()
    name = json.loads(export)["exportedApplication"]["name"]

    existing_id = None
    for application in client.api("GET", f"/api/v1/applications/home?workspaceId={workspace_id}"):
        if application["name"] == name:
            existing_id = application["id"]
        elif application["name"] == SAMPLE_APPLICATION:
            # Sample application Appsmith creates on a fresh instance.
            client.api("DELETE", f"/api/v1/applications/{application['id']}")

    # Updating in place keeps the application and page ids, so its address
    # stays the same from one installation to the next.
    application = client.import_application(workspace_id, export, existing_id)["application"]

    for datasource in client.api("GET", f"/api/v1/datasources?workspaceId={workspace_id}"):
        for environment_id, storage in datasource["datasourceStorages"].items():
            configuration = storage["datasourceConfiguration"]
            configuration["endpoints"] = [{"host": DATASOURCE_HOST, "port": 5432}]
            configuration["authentication"] = {
                "authenticationType": "dbAuth",
                "databaseName": os.environ["POSTGRES_DB"],
                "username": APP_ROLE,
                "password": app_role_password(),
            }
            client.api("PUT", "/api/v1/datasources/datasource-storages", {
                "id": storage["id"], "datasourceId": datasource["id"],
                "environmentId": environment_id, "datasourceConfiguration": configuration,
            })

    client.api("POST", f"/api/v1/applications/publish/{application['id']}")
    client.api("PUT", f"/api/v1/applications/{application['id']}/changeAccess", {"publicAccess": True})
    # Appsmith needs the page in the address: /app/<application>/<page>-<page id>.
    pages = client.api("GET", f"/api/v1/pages?applicationId={application['id']}&mode=PUBLISHED")["pages"]
    home = next(page for page in pages if page["isDefault"])
    return f"/app/{application['slug']}/{home['slug']}-{home['id']}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default=f"http://localhost:{os.environ.get('APPSMITH_PORT', '8080')}",
                        help="Appsmith base URL used by this command")
    parser.add_argument("--public-url", help="address shown in the final message (default: --url)")
    args = parser.parse_args()
    path = install(args.url)
    print(f"Application available at {(args.public_url or args.url).rstrip('/')}{path}")
