# LAN Meter

LAN Meter 是一款可自托管的网络测速工具。可部署在家庭或办公室局域网，也可部署到自己的云服务器，测量电脑、手机等终端与测速节点之间的下载、上传速度及链路质量。

**账号密码保护：** 必须登录后才能使用测速功能。部署者自行设置密码，只有获得账号凭据的人才能发起测试，避免测速服务对所有访客开放。

测试结果和历史记录保存在你部署的服务中。部署在云服务器时，可用于观察云服务器与个人终端之间的网络表现。

## 功能

- 下载与上传速度测试，支持 Mbps 和 MB/s 单位
- 测速前检测平均延迟、抖动和 HTTP 探测失败率
- 显示测试者来源 IP，并保留最近测速记录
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
2. 复制 `.env.example` 为 `.env`，并设置一个仅供此服务使用的密码。账号默认是 `admin`，可自行修改；项目不再提供默认密码。
3. 在此文件夹运行：

   ```sh
   docker compose up -d --build
   ```

4. 在服务电脑上查看局域网 IPv4 地址，然后在其他设备访问 `http://服务电脑IP:8787`。
5. 如果设备无法连接，在服务电脑的防火墙中允许 TCP 8787 的局域网连接。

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
SPEEDTEST_BIND_IP=0.0.0.0
```

部署后常用命令：

```sh
docker compose logs -f
docker compose stop
docker compose start
docker compose down
```

历史记录存放在 Docker 命名卷 `lan_meter_data`，重建容器后仍会保留。执行 `docker compose down -v` 会删除历史记录。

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

也可以安装 Python 3.10+，双击 `start.bat`。首次启动时会隐藏输入密码；登录账号默认为 `admin`，密码是刚才设置的内容。也可以预先设置 `SPEEDTEST_USER` 和 `SPEEDTEST_PASSWORD` 环境变量。再访问 `http://服务电脑IP:8787`。Docker Compose 和本机 Python 服务不能同时占用同一个主机端口。

只在可信任的内网使用，不要把 8787 端口转发到公网。
