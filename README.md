# JupyterHub 单机离线部署

这个发行包面向已安装 Docker Engine 和 Docker Compose v2 的 Linux x86-64 主机。
Hub 镜像包含 NativeAuthenticator、DockerSpawner 和任务执行入口。Notebook 镜像
包含 JupyterLab、Python 内核及 `offline-run`。Compose 启动 Hub，用户登录后
由 DockerSpawner 启动各自的 Notebook。

## 离线启动

从同一个 Release 获取两份 `*.tar.gz`、`SHA256SUMS`、`docker-compose.yml`
和 `jupyterhub_config.py`，复制到离线主机的同一目录。

```bash
sha256sum -c SHA256SUMS
docker image load -i offline-hub-linux-amd64.tar.gz
docker image load -i offline-notebook-linux-amd64.tar.gz
export HUB_ADMIN=your_admin_username
docker compose up -d
```

Hub 默认监听宿主机的 `127.0.0.1:8000`，可以用 `HUB_PORT` 改端口。
远端访问请在主机上配置 HTTPS 反向代理，或使用 SSH 本地端口转发。
首次开放给其他用户前，由管理员先访问 `/hub/signup`，注册与
`HUB_ADMIN` 一致的账号。普通用户注册后由管理员在 `/hub/authorize`
审批。Hub 数据和用户 `work` 目录使用命名卷。移除账号后若要复用同名账号，
须先归档并处理旧用户数据卷，避免把遗留数据分给新用户。

## 在 Notebook 中启动独立执行容器

在 JupyterLab 终端执行下面的示例。也可以在 Notebook 单元格中加 `!` 前缀。

```bash
offline-run offline-notebook:1.0.0 -- python -c 'print(sum(range(10)))'
```

预期输出 `45`。命令在另一个短时容器中运行，返回日志和退出码，随后清理容器。
执行容器使用非 root 身份，关闭网络，限制为 1 CPU、512 MiB 内存和约 60 秒执行时间。
命令从 `/tmp` 运行，执行容器只能访问自身镜像内容和临时目录。需要处理的代码、数据或
依赖应随执行镜像预装。当前入口返回日志和退出码，适合短时任务。

管理员可以在离线主机上加载额外的执行镜像并更新允许清单。镜像需要支持非 root
运行，且不能声明 Docker `VOLUME`。允许清单使用空格分隔的完整镜像标签。

```bash
docker image load -i team-task-linux-amd64.tar.gz
export EXECUTION_IMAGES='offline-notebook:1.0.0 team-task:1.0.0'
docker compose up -d
```

Docker socket 只挂载至 Hub。用户可以选择已获准的镜像和命令，宿主机挂载、
端口映射及特权模式由平台固定为禁用。此部署面向经审批的可信内部用户。
若服务于相互不信任的租户，应采用独立用户域名和专用执行隔离。

## 重建和验证

构建需要能访问 Quay 和 PyPI，目标主机运行时只读本地镜像。

```bash
docker build --platform linux/amd64 -f Dockerfile.hub -t offline-hub:1.0.0 .
docker build --platform linux/amd64 -f Dockerfile.notebook -t offline-notebook:1.0.0 .
python -m unittest -v
```

`smoke.py` 用于一次性全新测试部署。将 `HUB_ADMIN` 和 `HUB_PORT`
设为测试部署对应的值，再执行 `python smoke.py`。它会创建测试管理员、登录、
启动 Notebook、检查 Docker socket 访问边界，并实际提交一个任务。
