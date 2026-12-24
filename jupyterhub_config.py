import os
from pathlib import Path

import nativeauthenticator
from offline_runner import DEFAULT_IMAGE, handler_class

c = get_config()
c.JupyterHub.bind_url = "http://0.0.0.0:8000"
c.JupyterHub.hub_bind_url = "http://0.0.0.0:8081"
c.JupyterHub.hub_connect_url = "http://hub:8081"
c.JupyterHub.db_url = "sqlite:////srv/jupyterhub/jupyterhub.sqlite"
c.JupyterHub.cookie_secret_file = "/srv/jupyterhub/jupyterhub_cookie_secret"
c.JupyterHub.authenticator_class = "native"
c.JupyterHub.template_paths = [str(Path(nativeauthenticator.__file__).parent / "templates")]
c.Authenticator.admin_users = {os.environ["HUB_ADMIN"].strip().lower()}
c.Authenticator.allow_all = True  # NativeAuthenticator still requires approval.
c.NativeAuthenticator.open_signup = False
c.NativeAuthenticator.minimum_password_length = 12
c.JupyterHub.spawner_class = "dockerspawner.DockerSpawner"
c.DockerSpawner.image = DEFAULT_IMAGE
c.DockerSpawner.pull_policy = "never"
c.DockerSpawner.network_name = "jupyterhub-offline-notebook"
c.DockerSpawner.use_internal_ip = True
c.DockerSpawner.remove = True
c.DockerSpawner.volumes = {"jupyterhub-offline-home-{username}": "/home/jovyan/work"}
c.DockerSpawner.notebook_dir = "/home/jovyan/work"
c.Spawner.cmd = ["start-singleuser.py"]
c.Spawner.default_url = "/lab"
c.Spawner.mem_limit = "2G"
c.Spawner.cpu_limit = 2
c.JupyterHub.extra_handlers = [(r"/api/offline-run", handler_class())]
