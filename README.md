# LAN Meter

LAN Meter 是一款可自托管的网络测速工具。可部署在家庭或办公室局域网，也可部署到自己的云服务器，测量电脑、手机等终端与测速节点之间的下载、上传速度及链路质量。

项目更新记录见 [CHANGELOG.md](CHANGELOG.md)。

**账号密码保护：** 必须登录后才能使用测速功能。部署者自行设置密码，只有获得账号凭据的人才能发起测试，避免测速服务对所有访客开放。

测试结果和历史记录保存在你部署的服务中。部署在云服务器时，可用于观察云服务器与个人终端之间的网络表现。

## 功能

- 下载与上传速度测试，支持 Mbps 和 MB/s 单位
- 测速前检测平均延迟、抖动和 HTTP 探测失败率
- 显示测试者来源 IP，并保留最近测速记录
- 高延迟或低速情况下按完整测试时长计算上传速度，避免短暂突发造成虚高结果
- 显示每次下载、上传及合计流量，历史记录同步显示总流量；流量使用十进制 MB、GB 等单位，仅统计测速数据，不含协议额外开销
- Docker 部署由 Caddy 提供 HTTPS；应用不会直接向局域网开放 HTTP 端口，登录 Cookie 使用 `Secure` 标记
- 主题切换：支持日间、夜间和自动模式；自动模式按浏览器本地时间在 07:00 至 19:00 使用日间主题，其余时间使用夜间主题
- 支持停止测速及历史记录
- 使用 Docker Compose 自托管，无需第三方测速平台

## 界面预览

### 电脑端：日间与夜间模式

<p align="center">
  <img src="docs/screenshots/desktop-day.jpg" alt="LAN Meter 电脑端日间模式" width="49%">
  <img src="docs/screenshots/desktop-night.jpg" alt="LAN Meter 电脑端夜间模式" width="49%">
</p>

### 手机端：日间与夜间模式

<p align="center">
  <img src="docs/screenshots/mobile-day.jpg" alt="LAN Meter 手机端日间模式" width="32%">
  <img src="docs/screenshots/mobile-night.jpg" alt="LAN Meter 手机端夜间模式" width="32%">
</p>

以上为真实页面截图；为保护内网信息，截图中的来源 IP 已替换为示例地址 `192.168.1.100`。

## Docker Compose 部署

需要已安装并运行 Docker Desktop（Windows/macOS）或 Docker Engine 与 Compose 插件（Linux）。
仓库提供标准文件名 `docker-compose.yml`，可直接运行下方命令启动。

1. 将此文件夹复制到要运行测速服务的电脑。
2. 复制 `.env.example` 为 `.env`，设置测速服务电脑的固定局域网 IP 或内网 DNS 名称，以及一个仅供此服务使用的密码。账号默认是 `admin`，可自行修改；项目不再提供默认密码。
3. 在此文件夹运行：

   ```sh
   docker compose up -d --build
   ```

4. 在其他设备访问 `https://LAN_METER_HOST:8787`，其中 `LAN_METER_HOST` 是 `.env` 中设置的固定 IP 或内网 DNS 名称。端口仍是 8787，只需把地址从 `http://` 改为 `https://`。
5. 如果设备无法连接，在服务电脑的防火墙中允许 TCP 8787 的局域网连接。
6. Docker Compose 使用 Caddy 本地 CA 为内网地址签发证书。首次访问前，把根证书导入每台客户端设备的受信任根证书存储；否则浏览器会显示证书警告。

## 离线部署包

无法让部署服务器访问 GitHub 或 Docker Hub 时，可从 [GitHub Releases](https://github.com/zhengyu1914-alt/lan-meter/releases/latest) 下载版本化离线包。每个版本包含 Linux/amd64 的 LAN Meter 与 Caddy 镜像、SHA-256 校验文件和独立的安装说明；服务器无需连接代码仓库或镜像仓库即可安装。详细步骤见[离线安装说明](INSTALL-OFFLINE.md)。

离线包按版本标签（例如 `v1.0.0`）发布。`main` 分支构建仍会在 GitHub Actions 保留 30 天的临时构建产物，正式下载请使用 Releases。

此 Docker Compose 部署只开放 HTTPS。`http://LAN_METER_HOST:8787` 不会自动跳转到 HTTPS，访问时连接重置属于预期行为；请直接使用 `https://` 地址。

例如 PowerShell：

```powershell
Copy-Item .env.example .env
notepad .env
docker compose up -d --build
```

在 `.env` 中设置账号和自选密码（将下面的密码说明替换成你设置的密码）：

```dotenv
SPEEDTEST_USER=admin
SPEEDTEST_PASSWORD=请设置一个仅供此服务使用的密码
LAN_METER_HOST=192.168.1.100
HTTPS_BIND_IP=0.0.0.0
HTTPS_PORT=8787
```

将 `LAN_METER_HOST` 改为测速服务电脑的固定局域网 IP（例如 `192.168.124.105`），或解析到该 IP 的内网 DNS 名称。不要使用会变动的 DHCP 地址。`HTTPS_PORT` 是客户端访问的主机端口，默认保持 8787。

Caddy 使用 `LAN_METER_HOST` 作为默认 SNI，使直接通过 IP 访问、未发送 SNI 的客户端也能选中对应的内网证书。

### 信任内网 HTTPS 证书

Caddy 首次启动后会在 `caddy_data` 卷中创建本地证书颁发机构。将根证书复制出来：

```sh
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./lan-meter-root.crt
```

把 `lan-meter-root.crt` 传到自己的客户端，并导入该设备的“受信任根证书颁发机构”。Windows 可在管理员 PowerShell 中执行：

```powershell
certutil -addstore -f Root .\lan-meter-root.crt
```

手机、macOS 和 Linux 需要在系统证书设置中安装并信任该根证书。只安装公开的 `root.crt`；不要导出或分享 Caddy 的 `caddy_data` 卷中的 CA 私钥。证书建立信任后，访问地址必须与 `LAN_METER_HOST` 一致。

部署后常用命令：

```sh
docker compose logs -f
docker compose stop
docker compose start
docker compose down
```

历史记录存放在 Docker 命名卷 `lan_meter_data`，Caddy 的本地 CA 存放在 `caddy_data`，重建容器后都会保留。执行 `docker compose down -v` 会删除历史记录和 CA；重新创建 CA 后，需要在客户端重新安装新根证书。

## 测速说明

- 每次完整测试会分别测量下载和上传，并显示最近 30 条记录；服务端最多保留 500 条。
- 带宽测试前先做 20 次 HTTP 往返探测，计算平均延迟、相邻成功探测 RTT 的平均变化量（抖动）和探测失败率。
- 下载和上传各用 4 条并发连接，减轻单连接及每次请求往返造成的速度限制。
- 测试载荷使用不可压缩数据，避免压缩让结果虚高。
- 探测丢包率按 HTTP 请求失败数估算，代表浏览器到服务端的应用层探测结果，不等同于 ICMP 层丢包率。
- 上传实时读数和最终值采用服务端收到的字节数；服务端日志会记录每个上传请求的接收速率。
- 进行中的测试可以停止；未完成的测试不会写入历史记录。
- 中央读数是当前阶段累计速度；测试完成后会清空，侧栏保留各阶段全程平均速度。
- 可手动选择日间或夜间主题，也可使用自动模式；自动模式按浏览器本地时间在 07:00 至 19:00 使用日间主题，其余时间使用夜间主题。
- 登录页不预填账号；账号和密码需由使用者输入。
- 若来源 IP 显示 `127.0.0.1`，浏览器正在测速电脑本机回环地址。请用另一台设备访问服务器的局域网 IP，否则测到的不是实际 LAN 链路速度。
- 速度也受 Wi-Fi、网卡、网线和服务器负载影响。

## 本机 Python 启动

也可以安装 Python 3.10+，双击 `start.bat`。首次启动时会隐藏输入密码；登录账号默认为 `admin`，密码是刚才设置的内容。也可以预先设置 `SPEEDTEST_USER` 和 `SPEEDTEST_PASSWORD` 环境变量。本机 Python 启动方式仍使用 HTTP，适合本机验证；需要 HTTPS 时请使用 Docker Compose 部署。Docker Compose 和本机 Python 服务不能同时占用同一个主机端口。

Docker 部署不再直接向局域网发布 HTTP 8787 端口；Caddy 在容器内的标准 HTTPS 443 端口终止 TLS，并通过 host 8787 对外提供服务。测速应用只接受 Caddy 容器的内部转发。容器内代理到应用的流量留在本机 Docker 网络中。
部署在反向代理后时，应用从 Caddy 转发头读取客户端 IP，保留界面和测速记录中的来源 IP。

默认 Caddy 内网证书适用于自己管理的局域网客户端。若要从公网访问，请使用自己的域名和受公开信任的 TLS 证书，并限制防火墙访问范围；不要把 8787 端口直接开放到公网。
