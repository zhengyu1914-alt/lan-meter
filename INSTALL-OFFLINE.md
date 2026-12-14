# 离线安装 LAN Meter

此安装包为 Linux/amd64，包含 LAN Meter 和 Caddy 的 Docker 镜像。服务器安装 Docker Engine 和 Docker Compose 插件后，无需访问 GitHub、Docker Hub 或其他镜像仓库即可启动。

## 上传并解压

把 `lan-meter-offline-linux-amd64.tar.gz` 上传到服务器，然后运行：

```sh
mkdir -p ~/lan-meter-offline
tar -xzf lan-meter-offline-linux-amd64.tar.gz -C ~/lan-meter-offline --strip-components=1
cd ~/lan-meter-offline
```

如同时下载了 `.sha256` 文件，可在压缩包所在目录校验：

```sh
sha256sum -c lan-meter-offline-linux-amd64.tar.gz.sha256
```

## 配置账号和访问地址

```sh
cp .env.example .env
nano .env
```

至少修改以下内容：

```dotenv
SPEEDTEST_USER=admin
SPEEDTEST_PASSWORD=请在此设置独立且足够强的密码
LAN_METER_HOST=服务器IP或域名
HTTPS_BIND_IP=0.0.0.0
HTTPS_PORT=8787
```

`LAN_METER_HOST` 必须与之后浏览器访问的主机名或 IP 完全一致。不要把 `.env` 上传到公开位置。

## 导入镜像并启动

```sh
docker load -i images.tar
docker compose up -d
docker compose ps
docker compose logs --tail=50
```

浏览器使用 `https://服务器IP或域名:8787/` 访问。此配置只开放 HTTPS；HTTP 不能访问是预期行为。请在云防火墙和服务器防火墙中只允许需要测速的来源访问 TCP 8787，不要向整个公网开放。

## HTTPS 证书

Caddy 会为 `LAN_METER_HOST` 生成内网证书。首次访问时，浏览器可能提示证书不受信任。可从服务器导出公开根证书：

```sh
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./lan-meter-root.crt
```

将 `lan-meter-root.crt` 安全地传给需要访问的客户端，并在客户端受信任的根证书存储中安装。只安装 `root.crt`，不要分享 Caddy 数据卷里的 CA 私钥。

若要通过公网域名访问并让普通浏览器默认信任 HTTPS 证书，需要配置公开 CA 签发的证书；当前离线包使用的内网 CA 不会被浏览器默认信任。公网部署时也应通过云防火墙限制测速端口的来源。

## 更新或迁移

新版离线包仍使用 `lan_meter_data` 和 `caddy_data` 命名卷。更新前先备份重要数据；在原 Compose 项目目录中替换程序和镜像后，导入新 `images.tar` 并执行：

```sh
docker load -i images.tar
docker compose up -d
```

不要运行 `docker compose down -v`，这会删除测速历史和 Caddy CA 数据。
