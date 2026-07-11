# 开发者总结：Google Ads MCP 服务开发实战与踩坑手记

本篇文档记录了我们在开发和调试 **Google Ads MCP 服务器** 过程中的核心技术发现、官方 SDK 踩坑记录、本地 OAuth 授权机制设计以及 GCP 权限配置的防抖防错指南。

---

## 🛠️ 1. Google Ads Python SDK 的 Protobuf 掩码序列化 Bug

在对谷歌广告进行修改（如暂停广告活动、更改预算、修改关键词出价等写操作）时，必须向谷歌服务器提交更新掩码（Field Mask），通知服务器“仅修改特定字段”。

### ❌ 遇到的坑：
在使用谷歌官方 SDK 内置的 `protobuf_helpers.field_mask(None, campaign)` 生成掩码时，由于官方 Python SDK 使用了 `proto-plus` 库对底层的 Protobuf 字节结构进行了二次封装，导致 Helper 函数无法识别封装对象，从而**产生空的更新掩码**。在连线生产环境 API 时会抛出 `AttributeError` 报错或修改无响应。

### 🔑 解决方案：
我们通过直接读取封装器对象的私有属性 `._pb`，提取最底层的原生 Protobuf 原始对象，绕过了封装缺陷：
```python
field_mask = protobuf_helpers.field_mask(None, campaign._pb)
```
此方法保证了所有 `Mutate` 写操作（更改状态、预算、出价）能够 100% 执行成功。

---

## 🔐 2. 异步离线本地 OAuth 2.0 授权循环设计

为了保护客户的密钥隐私，同时省去高成本的实时视频屏幕共享（远程桌面配合），我们设计了一套**全自动的本地重定向捕获流**。

### ⚙️ 实现机制：
1.  **动态空闲端口捞取**：`auth_helper.py` 创建一个 TCP 套接字并绑定在 `0` 端口上。操作系统会自动为其分配一个当前可用的临时空闲端口（例如 5173）。脚本记录该端口后立即释放套接字。
2.  **本地 WSGI 监听**：使用 Python 内置的 `wsgiref.simple_server` 在该端口上启动一个单次生命周期的 Web 服务器。
3.  **重定向捕获**：当客户在浏览器中点击“允许授权”后，谷歌服务器会将验证码（Authorization Code）重定向送回 `http://localhost:{port}`，被我们本地监听的 WSGI 服务捕获并自动提取验证码。
4.  **自动写入配置**：脚本在后台自动向谷歌兑换长期有效的 `refresh_token`，并写入本地 `google-ads.yaml` 配置文件，整个流程 5 分钟内可由客户独立闭环。

---

## 🚫 3. GCP OAuth 同意屏幕的 Testing 模式拦截问题

### ❌ 遇到的坑：
当 Google Cloud (GCP) 项目的 OAuth 同意屏幕处于“测试（Testing）”状态时，若登录的 Google 账号与创建 GCP 项目的账号不同，谷歌会抛出以下错误：
> **Error 403: access_denied / This app hasn't completed verification**

### 🔑 解决方案：
1.  引导客户前往其 GCP 控制台。
2.  导航至 **Google Auth Platform (谷歌授权平台)** -> **Audience (测试受众)**。
3.  在 **Test Users (测试用户)** 下点击 **"+ ADD USERS"**，将准备用来登录授权的谷歌账号邮箱添加进去，即可顺利通过授权拦截。

---

## ⚡ 4. FastMCP 的标准输入输出（stdio）日志隔离

MCP 协议在 stdio 模式下，依赖标准输出 `stdout` 传输 JSON-RPC 消息。

### ❌ 遇到的坑：
如果程序中存在任何普通的 `print()` 语句或第三方库输出的 debug/info 信息，这些杂讯会直接混入 `stdout`，导致 Claude 端的 JSON 协议解析器破损（Protocol Parsing Error），从而加载服务器失败。

### 🔑 解决方案：
在 `server.py` 中对 `logging` 进行强制初始化，将所有输出流导向标准错误 `sys.stderr`：
```python
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s", stream=sys.stderr)
```
这样所有的调试日志、SDK 启动信息都会安全地流入 stderr，而 `stdout` 仅用于传输干净的 JSON-RPC 数据，保证服务器加载的极高稳定性。

---

## 📐 5. A4 纸张 PDF 导出排版优化

在利用无头 Chromium（Headless Chromium）将 Markdown 渲染输出为 A4 纸张 PDF 提案时，高分辨率的图片容易发生**右侧/底部截断（Overflow）**，或者**中文字体渲染为豆腐块（方框问号）**。

### 🔑 解决方案：
1.  **CSS 样式重置**：在渲染 HTML 的 CSS 中，对图片节点强制执行 `max-width: 100%; height: auto; object-fit: contain;`，确保任意比例的截图能自动缩放适应 A4 宽度。
2.  **中文字体补全**：在 Nix 运行环境中显式安装 `noto-fonts` 和 `noto-fonts-cjk-sans`（思源黑体），并通过环境变量 `FONTCONFIG_FILE` 强制挂载，彻底根除了 Linux 容器内 Chromium 导出的豆腐块问题。
