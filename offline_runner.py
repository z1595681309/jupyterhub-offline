"""Run one short, isolated task per authenticated JupyterHub user."""

import asyncio
import os


DEFAULT_IMAGE = "offline-notebook:1.0.0"
TIMEOUT = 60
_busy_users = set()


def validate_request(body, allowed):
    if not isinstance(body, dict) or set(body) != {"image", "command"}:
        raise ValueError("Expected only image and command.")
    image, command = body["image"], body["command"]
    if not isinstance(image, str) or image not in allowed:
        raise ValueError("Image is not approved.")
    if (
        not isinstance(command, list)
        or not 1 <= len(command) <= 32
        or any(not isinstance(arg, str) or "\0" in arg or len(arg) > 2048 for arg in command)
        or not command[0]
    ):
        raise ValueError("command must be a non-empty argument list.")
    return image, command


def run_task(image, command):
    import docker
    import requests

    client = docker.from_env(timeout=10)
    container = None
    try:
        local_image = client.images.get(image)
        if local_image.attrs["Config"].get("Volumes"):
            raise ValueError("Execution images must not declare volumes.")
        container = client.containers.create(
            local_image.id,
            command=command[1:],
            entrypoint=[command[0]],
            init=True,
            user="65534:65534",
            working_dir="/tmp",
            network_mode="none",
            read_only=True,
            tmpfs={"/tmp": "rw,nosuid,nodev,noexec,size=64m,mode=1777"},
            environment={"HOME": "/tmp"},
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            mem_limit="512m",
            memswap_limit="512m",
            nano_cpus=1_000_000_000,
            pids_limit=128,
            log_config={"type": "json-file", "config": {"max-size": "128k", "max-file": "1"}},
            labels={"app": "jupyterhub-offline-runner"},
        )
        container.start()
        try:
            result = container.wait(timeout=TIMEOUT)["StatusCode"]
        except requests.exceptions.ReadTimeout:
            return {"exit_code": 124, "output": "Execution timed out."}
        output = container.logs(tail=200)[-32768:].decode("utf-8", "replace")
        return {"exit_code": result, "output": output}
    finally:
        try:
            if container is not None:
                container.remove(force=True, v=True)
        finally:
            client.close()


def handler_class():
    from docker.errors import DockerException, ImageNotFound
    from jupyterhub.apihandlers.base import APIHandler
    from jupyterhub.user import User
    from tornado.web import HTTPError

    class RunHandler(APIHandler):
        _accept_cookie_auth = False

        async def post(self):
            user = self.current_user
            if not isinstance(user, User):
                raise HTTPError(403, "A JupyterHub user token is required.")
            if len(self.request.body) > 16_384:
                raise HTTPError(413)
            allowed = set(os.environ.get("EXECUTION_IMAGES", DEFAULT_IMAGE).split())
            try:
                image, command = validate_request(self.get_json_body(), allowed)
            except ValueError as error:
                raise HTTPError(400, str(error)) from error
            if user.name in _busy_users or len(_busy_users) >= 4:
                raise HTTPError(429, "Execution slots are busy.")
            _busy_users.add(user.name)
            task = asyncio.create_task(asyncio.to_thread(run_task, image, command))
            task.add_done_callback(lambda _: _busy_users.discard(user.name))
            try:
                self.finish(await asyncio.shield(task))
            except ImageNotFound as error:
                raise HTTPError(400, "Approved image has not been loaded on the host.") from error
            except ValueError as error:
                raise HTTPError(400, str(error)) from error
            except DockerException as error:
                self.log.warning("Offline task failed: %s", type(error).__name__)
                raise HTTPError(502, "Container execution failed.") from error

    return RunHandler
