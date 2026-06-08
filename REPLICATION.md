# 复刻指南（给 AI / 实现者阅读）

本文档描述如何在一台**全新的 Kindle Paperwhite 3** 上，从零复刻「Claude Code 用量看板」。包含技术栈、完整步骤、所有脚本，以及一路踩过的坑和最终取舍——**先读完「关键取舍」再动手，能少走很多弯路。**

---

## 0. 目标与最终架构

- Mac 上跑一个 Bun 服务器（`server.ts`），读 **CodexBar** 本地缓存，渲染成网页 `/usage`。
- 越狱 Kindle 用 KUAL 命令 `;log runme`，**停掉 GUI、用内置浏览器全屏**打开 `http://<MAC_IP>:3456/usage`。
- 通信走 **WiFi**（同一局域网）。Kindle 端不算任何数据，纯展示服务器渲染好的 HTML。

```
CodexBar(Mac App) → 本地JSON缓存 → server.ts(Bun:3456) ──WiFi──> Kindle内置浏览器(全屏)
```

---

## 1. 技术栈

| 层 | 用什么 |
|---|---|
| Mac 服务端 | Bun + TypeScript，单文件 `server.ts`，零依赖，监听 `0.0.0.0:3456` |
| 页面渲染 | 服务端字符串拼 HTML。**必须用 table + float 布局，Kindle 浏览器不支持 flexbox** |
| 数据源 | CodexBar 写在本地的两个 JSON（见下），不要自己从 `~/.claude` 日志算 |
| Kindle 越狱 | LanguageBreak（FW ≤ 5.16.2.1.1）；KUAL + MRPI（MRInstaller） |
| Kindle 全屏 | `stop lab126_gui`（停桌面框架）+ `lipc-set-prop com.lab126.appmgrd start "app://com.lab126.browser?<url>"` |
| 提权 | KUAL 扩展是**非 root**；停 GUI/写系统文件必须走越狱的 `;log runme`（root） |
| 防 OTA | `renameotabin`（重命名 OTA 升级二进制，防固件升级破坏越狱） |

---

## 2. 数据源（CodexBar 缓存）

**前提：Mac 装了 [CodexBar](https://github.com/steipete/CodexBar) 并运行**，它会持续刷新这两个文件：

1. `~/Library/Group Containers/Y5PE65HELJ.com.steipete.codexbar/widget-snapshot.json`
   - `entries[].primary` = 会话(5h)：`usedPercent`, `resetsAt`
   - `entries[].secondary` = 每周(7d)：同上
   - `entries[].tertiary` = Sonnet：`usedPercent`
   - `entries[].tokenUsage` = `sessionCostUSD`(今日), `sessionTokens`, `last30DaysCostUSD`, `last30DaysTokens`
   - `entries[].dailyUsage[]` = `{dayKey, costUSD, totalTokens}`（每日图）
2. `~/Library/Caches/CodexBar/cost-usage/claude-v2.json`
   - `days[dayKey][modelName] = [input, cacheRead, cacheCreate, output, costNanos, msgs, reqs]`
   - 按模型聚合：tok = `input+cacheCreate+output`，cost = `costNanos/1e9`。用来做 **By Model**。

> ⚠️ **不要自己算费用**。早期版本从原始日志自算，把 cacheRead 按次累加 → 结果比真实高了好几倍。CodexBar 已经按正确口径算好（还能拿到 Anthropic 的真实额度%），直接读它。

---

## 3. 复刻步骤

### 3.1 越狱 Kindle（如果还没越狱）
- PW3 固件须 ≤ **5.16.2.1.1**（最高可越狱版本）。用 **LanguageBreak**（langpicker 漏洞）。
- 越狱后：装 **KUAL + MRPI**（`Update_KUALBooklet_*.bin` 和 MRInstaller 放进 `/mnt/us/mrpackages/`，`;log mrpi` 安装）。
- 装 **renameotabin** 屏蔽 OTA（放 `/mnt/us/extensions/`，KUAL 里运行一次）。
- **设备保持未注册、勿联网升级**——升级即越狱失效。
- 验证越狱活着：搜索框输入 `;log`，左上角应出现文字。
- `;log runme` 会以 **root** 运行 `/mnt/us/runme.sh`（这是后面全屏的关键）。

### 3.2 Mac 服务端
```bash
# 装 Bun: https://bun.sh
cd <项目目录>
bun server.ts          # 监听 0.0.0.0:3456
```
- 确认 CodexBar 在跑。
- 浏览器开 `http://localhost:3456/usage` 应能看到看板（Chrome 能看，最终样子以 Kindle 浏览器为准）。
- 建议配 **launchd 开机自启**。

### 3.3 Kindle 端脚本（放 `/mnt/us/`，插 USB U盘模式拷入）

**`/mnt/us/ccd_macip`** —— 存 Mac 当前局域网 IP（一行，如 `192.168.1.50`）。

**`/mnt/us/runme.sh`** —— `;log runme` 调用（root）：
```sh
#!/bin/sh
# 一次性还原原版屏保(如果之前替换过); 可选
if [ -d /mnt/us/ccdash_ss_backup ] && [ ! -f /mnt/us/.ss_restored ]; then
  mntroot rw 2>/dev/null
  for f in /mnt/us/ccdash_ss_backup/bg_ss*.png; do cp "$f" "/usr/share/blanket/screensaver/$(basename "$f")" 2>/dev/null; done
  mntroot ro 2>/dev/null
  touch /mnt/us/.ss_restored
fi
pkill -f fsbrowser.sh 2>/dev/null
sleep 1
# setsid 关键: 让 fsbrowser 脱离当前会话, 停 GUI 时不会被一起杀掉
setsid sh /mnt/us/fsbrowser.sh >/dev/null 2>&1 < /dev/null &
```

**`/mnt/us/fsbrowser.sh`** —— 全屏逻辑：
```sh
#!/bin/sh
LOG=/mnt/us/fs.log
[ -f /etc/upstart/functions ] && . /etc/upstart/functions   # 关键: source 后 stop/start 才有正确环境
IP=$(cat /mnt/us/ccd_macip 2>/dev/null | tr -d " \r\n")
URL="http://$IP:3456/usage"
sleep 2
trap "" TERM HUP
stop lab126_gui                                              # 停桌面 → 浏览器才会无地址栏全屏
usleep 2500000
lipc-set-prop com.lab126.appmgrd start "app://com.lab126.browser?${URL}"
# 等退出: 监听电源键 lipc 事件 + 任意 /dev/input 输入(点屏/按键)
rm -f /tmp/ccexit
( lipc-wait-event com.lab126.powerd PowerButtonQuickPress 2>/dev/null; echo lipc>/tmp/ccexit ) &
sleep 6
for ev in /dev/input/event*; do ( dd if="$ev" of=/dev/null bs=16 count=1 2>/dev/null; echo input>/tmp/ccexit ) & done
while [ ! -f /tmp/ccexit ]; do sleep 1; done
pkill -f "dd if=/dev/input" 2>/dev/null
trap - TERM HUP
start lab126_gui                                            # 重启桌面 → 回首页(未注册设备会过欢迎页)
```

### 3.4 Mac 端 IP 助手 `write_kindle_ip.sh`
```bash
#!/bin/bash
IP=$(ipconfig getifaddr en0 2>/dev/null)
[ -z "$IP" ] && IP=$(ifconfig 2>/dev/null | grep "inet " | grep -v 127.0.0.1 | awk '{print $2}' | head -1)
V=/Volumes/Kindle
[ -d "$V" ] || { echo "Kindle 未挂载(请插 USB 进 U 盘模式)"; exit 1; }
echo "$IP" > "$V/ccd_macip"; sync
diskutil eject "$V"     # 弹出 → Kindle 回正常模式, 看板用新 IP
```
换网络时：Kindle 连当地 WiFi → 插 Mac → 跑这个脚本。

### 3.5 使用
- 打开看板：KUAL 搜索框 `;log runme`
- 退出：点屏 / 按电源 → 桌面重启回首页
- 重进：再 `;log runme`

---

## 4. 关键取舍 / 踩过的坑（务必读）

1. **怎么在墨水屏上显示**——试了 4 种，最后用浏览器：
   - `eips -g`：**打不开 `/dev/fb0`**（GUI 框架独占，任何状态都不行）。✗
   - `fbink`：能打开 fb0，但 **KOReader 自带的 fbink 关了图片支持**（`Image=No`），`-g file=png` 失败；可改用「raw 写 /dev/fb0 + `fbink -s`」绕过（见 `topng_raw.py`），但 fbink 画上去会**盖住打开的应用**、且要永不休眠，体验差。✗
   - **替换系统屏保图**（`/usr/share/blanket/screensaver/bg_ss*.png`）：锁屏才显示、需 root、框架缓存导致刷新难，用户觉得「怪异」。✗
   - **浏览器全屏**（最终方案）：✓
2. **USB 直连不行**：USBNetwork 包能装上 PW3，但 **Apple Silicon Mac 不支持 RNDIS**（HoRNDIS 在 Apple 芯片上也加载不了），CDC ECM 也起不来 → USB 网卡建不出来。所以**只能走 WiFi**。
3. **Kindle 浏览器不支持 flexbox**——`display:flex` 排版会错乱。页面**必须用 table + float**。
4. **全屏靠 `stop lab126_gui`**，但有两个坑：
   - 必须先 `. /etc/upstart/functions` 才能成功 stop/start（否则报 "Upstart does not exist"）。
   - KUAL 扩展是**非 root**，停不了 GUI；必须走 `;log runme`（root）。
   - 启动 worker 要用 **`setsid`**，否则 `stop lab126_gui` 会把它一起杀掉，导致没人监听退出键。
5. **退出会过框架重启**：停了 GUI，退出就得 `start lab126_gui`，**未注册设备**会先过「欢迎/注册」OOBE 页 + 长进度条（约 15 秒）。注册设备会直接进首页（更快），但注册有 OTA 风险（已用 renameotabin 屏蔽，相对安全，本项目暂未注册）。**「全屏」和「秒退出」在未注册设备上不可兼得**。
6. **数据自算会错**：见第 2 节，务必读 CodexBar 缓存。
7. **IP 会变**：Mac 换网络 IP 就变。企业大网段没法扫描、Kindle 不支持 mDNS 解析 `.local`。最终用「插 Mac 时把当前 IP 写进 ccd_macip」的手动握手（`write_kindle_ip.sh`）。
8. **PW3 屏分辨率 1072×1448**（不是 758×1024）。早期 fbink 方案要按这个出图。
9. **退出键监听**：`PowerButtonQuickPress` 在停 GUI 后不一定触发，所以同时**直接读 `/dev/input/event*`**（点屏或按键都能退出），更可靠。

---

## 5. server.ts 渲染要点（改页面时看这里）

- 入口路由 `/usage` → `getUsageHTML()`，读两个 CodexBar 文件，拼 HTML 返回。
- 布局：`.win`(额度条) / `.tl`(费用磁贴, float) / `.mr`(模型行, float) / `<table class=chart>`(每日柱状, td valign=bottom + div 设 px 高)。
- `<meta http-equiv="refresh" content="60">` 自动刷新；`Cache-Control: no-cache`。
- 字号偏大以填满 1072×1448；尺寸是反复在真机上调出来的，改动后最好真机验证「一屏放得下、又不空」。
- `/dash.png`、`/dash.raw` 路由是**早期 fbink 方案**的遗留（headless Chrome 截图 + Python 转 framebuffer），现在不用，可忽略。
