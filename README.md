# LAN Meter 内网测速

简洁的局域网测速网页，包含账号登录、来源 IP 显示、下载和上传测速、停止控制及历史记录。测速数据只在浏览器与部署服务之间传输。

## 界面预览

<p align="center">
  <img src="docs/screenshots/login.png" alt="LAN Meter 登录页面" width="42%">
  <img src="docs/screenshots/dashboard.png" alt="LAN Meter 测速面板" width="56%">
</p>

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
- 可选择自动、日间或夜间主题。自动模式按浏览器本地时间在 07:00 至 19:00 显示日间主题。
- 登录页不预填账号；账号和密码需由使用者输入。
- 若来源 IP 显示 `127.0.0.1`，浏览器正在测速电脑本机回环地址。请用另一台设备访问服务器的局域网 IP，否则测到的不是实际 LAN 链路速度。
- 速度也受 Wi-Fi、网卡、网线和服务器负载影响。

## 本机 Python 启动

也可以安装 Python 3.10+，双击 `start.bat`。首次启动时会隐藏输入密码；登录账号默认为 `admin`，密码是刚才设置的内容。也可以预先设置 `SPEEDTEST_USER` 和 `SPEEDTEST_PASSWORD` 环境变量。再访问 `http://服务电脑IP:8787`。Docker Compose 和本机 Python 服务不能同时占用同一个主机端口。

只在可信任的内网使用，不要把 8787 端口转发到公网。
