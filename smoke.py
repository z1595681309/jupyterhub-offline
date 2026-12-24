"""End-to-end smoke test of a new stack with a fresh database."""

import http.cookiejar
from http.client import RemoteDisconnected
import os
import secrets
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor, Request


base = "http://127.0.0.1:" + os.environ.get("HUB_PORT", "8000")
username = os.environ["HUB_ADMIN"]
password = secrets.token_urlsafe(24)
cookies = http.cookiejar.CookieJar()
web = build_opener(HTTPCookieProcessor(cookies))


def get(path):
    return web.open(base + path, timeout=15)


def form(path, values):
    with get(path) as response:
        response.read()
    csrf = next(cookie.value for cookie in cookies if cookie.name == "_xsrf")
    data = urlencode({**values, "_xsrf": csrf}).encode()
    return web.open(Request(base + path, data=data, headers={"Referer": base + path}), timeout=35)


for attempt in range(30):
    try:
        with get("/hub/health"):
            break
    except (URLError, RemoteDisconnected):
        if attempt == 29:
            raise
        time.sleep(1)

for route, fields in (
    ("/hub/signup", {"signup_password": password, "signup_password_confirmation": password}),
    ("/hub/login", {"password": password}),
):
    with form(route, {"username": username, **fields}) as response:
        response.read()
        if route == "/hub/login":
            assert "/hub/login" not in response.url, response.url

for attempt in range(30):
    try:
        with get(f"/user/{username}/lab") as response:
            if f"/user/{username}/lab" in response.url:
                break
    except HTTPError as error:
        if error.code not in (424, 503):
            raise
    if attempt == 29:
        raise RuntimeError("Notebook did not start.")
    time.sleep(2)

name = f"jupyter-{username}"


def run(*args):
    return subprocess.run(
        ["docker", "exec", name, *args], text=True, capture_output=True, timeout=115
    )


no_socket = run("test", "!", "-S", "/var/run/docker.sock")
assert no_socket.returncode == 0, no_socket.stderr
rejected = run("offline-run", "not-approved:1", "--", "id")
assert rejected.returncode != 0 and "HTTP 400" in rejected.stderr, rejected.stderr
job = run(
    "offline-run", "offline-notebook:1.0.0", "--",
    "python", "-c", "import os,socket; print(os.getuid(),socket.gethostname())",
)
assert job.returncode == 0, job.stderr
uid, hostname = job.stdout.split()
assert uid == "65534" and hostname != run("hostname").stdout.strip(), job.stdout
print("PASS: NativeAuthenticator login, Notebook spawn, no Docker socket in Notebook, "
      "unapproved image rejected, isolated execution container returned output.")
