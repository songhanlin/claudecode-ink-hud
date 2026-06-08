# Claude Code 用量看板 · Kindle 全屏版

把一台**越狱的 Kindle Paperwhite 3** 改造成一块**常驻的 Claude Code 用量看板**——墨水屏、全屏、无地址栏，实时显示会话/每周额度、今日与近 30 天费用、按模型分布、每日费用图表。

数据**直接复用 [CodexBar](https://github.com/steipete/CodexBar) 的本地缓存**，所以数字和你 Mac 菜单栏里的 CodexBar 完全一致。

> 本项目 fork 自 [DangJin/claudecode-ink-hud](https://github.com/DangJin/claudecode-ink-hud)，但显示方案、数据源、布局已大幅重写。

---

## 展示效果

Kindle Paperwhite 3 全屏渲染（1072×1448 墨水屏，无任何浏览器/系统 chrome）：

<p align="center">
  <img src="imgs/demo.png" alt="Kindle 全屏 Claude Code 用量看板" width="380">
</p>

- **会话 / 每周 / Sonnet**：真实额度百分比 + 重置倒计时
- **今日 / 近 30 天**：费用 + token 用量
- **By Model**：按模型的费用与 token（近 30 天）
- **每日费用**：近 14 天柱状图
- 页面每 **60 秒**自动刷新

---

## 架构

```
┌─────────────── Mac ───────────────┐        WiFi        ┌──── Kindle PW3 ────┐
│  CodexBar (菜单栏 App, 已在跑)      │                    │                     │
│      ↓ 读本地缓存                  │                    │  KUAL + 越狱          │
│  server.ts (Bun, :3456)           │ ←─ 浏览器拉取 HTML ─ │  内置浏览器(全屏)     │
│      渲染 /usage 页面              │   http://<MacIP>    │  ;log runme 启动      │
└───────────────────────────────────┘    :3456/usage      └─────────────────────┘
```

- **Mac 端**：`server.ts` 是个 Bun 服务器，读 CodexBar 缓存 → 渲染成网页 `/usage`。
- **Kindle 端**：越狱后用 KUAL 的 `;log runme` 启动**内置浏览器全屏**打开 `http://<MacIP>:3456/usage`。
- 两端通过 **WiFi** 通信（需在同一局域网）。

---

## 为什么基于 CodexBar？

自己从 `~/.claude` 的原始日志算 token/费用**很容易算错**（缓存读取要不要计、按不按次累加，口径差异巨大——本项目早期自算出来比真实值高了好几倍）。而 **CodexBar 已经把这件事做对了**：它读相同的本地日志、按 API 计价，还能从 Anthropic 拿到**真实的额度百分比**（会话/每周「已使用 X%」，这是纯靠本地日志算不出来的）。

所以本项目**不重新发明计算**，直接读 CodexBar 写在本地的缓存：

| 数据 | 来源文件 |
|---|---|
| 额度% / 重置时间 / 今日·30天费用 / 每日图 | `~/Library/Group Containers/Y5PE65HELJ.com.steipete.codexbar/widget-snapshot.json` |
| 按模型费用/token | `~/Library/Caches/CodexBar/cost-usage/claude-v2.json` |

**前提：Mac 上装了 CodexBar 并在运行**（它负责刷新这些缓存）。

---

## 启动

需要 [Bun](https://bun.sh)：

```bash
cd <项目目录>            # 例如 ~/workspace/personal/claudecode-ink-hud
bun server.ts            # 监听 0.0.0.0:3456
```

- 本机预览：`http://localhost:3456/usage`
- Kindle 访问：`http://<Mac局域网IP>:3456/usage`
- 建议设成 **launchd 开机自启**（Mac 重启后服务不会停，否则 Kindle 会「加载出错」）。

---

## Kindle 上的用法

| 操作 | 方法 |
|---|---|
| 打开看板 | KUAL 搜索框输入 `;log runme` → 全屏 |
| 退出回桌面 | 点屏幕 / 按电源键（会过一次框架重启，约 15 秒；详见复刻文档「取舍」） |
| 重新进入 | 再 `;log runme` |
| 换网络后更新 Mac IP | Kindle 连当地 WiFi + 把 Kindle 插一下 Mac，运行 `./write_kindle_ip.sh` |

---

## 技术栈

- **服务端**：Bun + TypeScript（`server.ts`，单文件，无外部依赖）
- **渲染**：服务端拼 HTML（**table + float 布局**，因为 Kindle 浏览器不支持 flexbox）
- **数据**：读 CodexBar 本地 JSON 缓存
- **Kindle**：LanguageBreak 越狱、KUAL、内置浏览器（`com.lab126.browser`）、`lipc` / `stop lab126_gui` 实现全屏
- **可选**（早期方案，已弃用）：Headless Chrome 截图 + `fbink` 刷墨水屏（见 `topng_raw.py`）

---

## 文件说明

| 文件 | 作用 |
|---|---|
| `server.ts` | 主服务器 + 页面渲染（改样式/布局/数据都在这） |
| `write_kindle_ip.sh` | 把 Mac 当前局域网 IP 写进插着的 Kindle |
| `topng_raw.py` | 早期 fbink 方案的 PNG→framebuffer 转换（现未用） |
| `REPLICATION.md` | 在一台全新 Kindle 上从零复刻本项目的完整指南 |

---

## 复刻

想在另一台 Kindle 上从零搭一遍？见 **[REPLICATION.md](./REPLICATION.md)**。

## 致谢

- [DangJin/claudecode-ink-hud](https://github.com/DangJin/claudecode-ink-hud) — 最初的灵感与脚手架
- [steipete/CodexBar](https://github.com/steipete/CodexBar) — 数据源
- [NiLuJe](https://github.com/NiLuJe) — Kindle 越狱生态 / FBInk
