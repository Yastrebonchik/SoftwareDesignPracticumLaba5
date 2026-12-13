#!/usr/bin/env python3
"""Configure the local lab services after their first start."""
import argparse
import base64
import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--accept-nexus-eula", action="store_true",
                    help="Confirm the Sonatype Community Edition EULA for this local instance")
args = parser.parse_args()

os.chdir(Path(__file__).resolve().parent)
state = Path(".state")
nexus = "http://127.0.0.1:18081/service/rest/v1"
sonar = "http://127.0.0.1:19000/api"


def request(url, *, method="GET", auth=None, body=None, mime="application/json"):
    headers = {}
    if auth:
        raw = ":".join(auth).encode()
        headers["Authorization"] = "Basic " + base64.b64encode(raw).decode()
    if body is not None:
        headers["Content-Type"] = mime
    req = Request(url, data=body, method=method, headers=headers)
    with urlopen(req, timeout=30) as response:
        return response.read()


def post_json(path, data):
    request(nexus + path, method="POST", auth=nx_auth, body=json.dumps(data).encode())


def get_json(url, auth=None):
    return json.loads(request(url, auth=auth))


def post_form(path, data, auth):
    return request(sonar + path, method="POST", auth=auth, body=urlencode(data).encode(),
                   mime="application/x-www-form-urlencoded")


def ready(url, test=lambda body: True):
    for _ in range(240):
        try:
            if test(request(url)):
                return
        except (URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(5)
    raise SystemExit("Service readiness timeout: " + url)


def secret(name):
    return (state / name).read_text().strip()


nx_auth = ("admin", secret("nexus-admin"))


def configure_nexus():
    ready(nexus + "/status")
    try:
        get_json(nexus + "/security/users?userId=admin", nx_auth)
    except HTTPError as error:
        if error.code != 401:
            raise
        initial = subprocess.check_output(
            ["docker", "compose", "exec", "-T", "nexus", "cat", "/nexus-data/admin.password"],
            text=True).strip()
        request(nexus + "/security/users/admin/change-password", method="PUT", auth=("admin", initial),
                mime="text/plain", body=nx_auth[1].encode())

    agreement = get_json(nexus + "/system/eula", nx_auth)
    if not agreement["accepted"]:
        if args.accept_nexus_eula:
            post_json("/system/eula", {"accepted": True, "disclaimer": agreement["disclaimer"]})
            if not get_json(nexus + "/system/eula", nx_auth)["accepted"]:
                raise RuntimeError("Nexus EULA confirmation failed")
        else:
            raise SystemExit("Review the Nexus EULA in the UI before enabling publication.")

    repo = "notes-releases"
    repos = get_json(nexus + "/repositories", nx_auth)
    if repo not in [r["name"] for r in repos]:
        post_json("/repositories/raw/hosted", {"name": repo, "online": True,
                  "storage": {"blobStoreName": "default", "strictContentTypeValidation": False,
                              "writePolicy": "ALLOW_ONCE"}})
    role = "notes-publisher"
    if role not in [r["id"] for r in get_json(nexus + "/security/roles", nx_auth)]:
        privileges = ["nx-repository-view-raw-" + repo + "-" + op for op in ("read", "browse", "add", "edit")]
        post_json("/security/roles", {"id": role, "name": role, "description": "Jenkins notes releases",
                                     "privileges": privileges, "roles": []})
    if "notes-ci" not in [u["userId"] for u in get_json(nexus + "/security/users?userId=notes-ci", nx_auth)]:
        post_json("/security/users", {"userId": "notes-ci", "firstName": "Notes", "lastName": "CI",
                  "emailAddress": "notes-ci@example.invalid", "password": secret("jenkins/nexus"),
                  "status": "active", "roles": [role]})
    print("Nexus repository and publisher ready", flush=True)


def configure_sonar():
    ready(sonar + "/system/status", lambda body: json.loads(body)["status"] == "UP")
    sq_auth = ("admin", secret("sonar-admin"))
    if not get_json(sonar + "/authentication/validate", sq_auth)["valid"]:
        post_form("/users/change_password", {"login": "admin", "previousPassword": "admin",
                                            "password": sq_auth[1]}, ("admin", "admin"))
    project = "notes-api"
    if not get_json(sonar + "/projects/search?projects=" + project, sq_auth)["components"]:
        post_form("/projects/create", {"project": project, "name": "Notes API", "mainBranch": "master"}, sq_auth)
    token_file = state / "jenkins" / "sonar"
    if not token_file.exists():
        name = "jenkins-notes-analysis"
        tokens = get_json(sonar + "/user_tokens/search", sq_auth)["userTokens"]
        if any(t["name"] == name for t in tokens):
            post_form("/user_tokens/revoke", {"name": name}, sq_auth)
        data = post_form("/user_tokens/generate", {"name": name, "type": "PROJECT_ANALYSIS_TOKEN",
                                                  "projectKey": project}, sq_auth)
        os.umask(0o027)
        token_file.write_text(json.loads(data)["token"] + "\n")
    print("SonarQube project and analysis token ready", flush=True)


with ThreadPoolExecutor(max_workers=2) as pool:
    tasks = [pool.submit(configure_nexus), pool.submit(configure_sonar)]
    for task in tasks:
        task.result()
