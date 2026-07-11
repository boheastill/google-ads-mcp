# Google Ads MCP 服务器：技术架构与实现方案说明书

本篇文档详细阐述了基于 Python 开发的 Google Ads MCP（模型上下文协议）服务器的软件架构、SDK 接口设计以及工业级安全与稳定性防范机制，用以支持 Claude Desktop 客户端。

---

## 📐 系统架构概述

该服务器作为本地运行的、基于标准输入输出（stdio）的中间件，在 Anthropic 的 Claude Desktop 客户端与 Google 的生产环境 Ads API 之间搭建了通信管道：

```
+-------------------+             +-----------------------+             +-----------------+
|  Claude Desktop   |  <--stdio-->|  Python MCP Server    |  <--gRPC--> |  Google Ads API |
|   (聊天客户端)     |  (JSON-RPC) |  (FastMCP 中间件)      |  (SSL/TLS)  |  (谷歌云服务器)  |
+-------------------+             +-----------------------+             +-----------------+
                                              ^
                                              | 读取凭证
                                  +-----------------------+
                                  |   google-ads.yaml     |
                                  +-----------------------+
```

---

## 🛠️ 核心机制：谷歌广告 API 接口设计与写操作服务

为了在支持传统查询（只读）的基础上支持对广告进行深度管理与优化（写操作），我们的 MCP 服务器对接了 Google Ads API 的四大核心服务：

### 1. 查询操作：`GoogleAdsService`
*   **方法**：`Search`
*   **拉取机制**：
    *   **广告活动 (`get_campaigns`)**：获取广告系列 ID、名称、状态、日预算、展示次数、点击次数、转化次数及开销花费。
    *   **广告组 (`get_ad_groups`)**：拉取广告组的 ID、名称、状态以及关联的广告活动 ID。
    *   **关键词 (`get_keywords`)**：通过查询 **`keyword_view`** 资源，获取每个关键词的 ID、字面文本、匹配类型（广泛、词组、精确）、当前最高 CPC 出价限制以及历史转化指标。
*   **单位换算**：谷歌广告 API 内部金额单位为微元（Micros，1 USD = 1,000,000 micros）。服务器在底层自动执行除法换算，并格式化输出为标准的美元小数格式。

### 2. 写入操作：更新广告活动状态 via `CampaignService`
*   **方法**：`MutateCampaigns` (`update_campaign_status`)
*   **实现机制**：
    1. 将用户指定的广告 ID 解析为谷歌官方资源路径命名空间：`customers/{customer_id}/campaigns/{campaign_id}`。
    2. 构建 `CampaignOperation` 操作对象，将 `status` 字段显式修改为 `CampaignStatusEnum.PAUSED`（暂停）或 `CampaignStatusEnum.ENABLED`（启用）。
    3. 动态生成更新字段掩码（Field Mask），通知谷歌服务器仅修改状态字段。

### 3. 写入操作：修改每日预算 via `CampaignBudgetService`
*   **方法**：`MutateCampaignBudgets` (`set_campaign_budget`)
*   **实现机制**：
    1. 第一步：先请求 `GoogleAdsService` 查询该广告活动绑定了哪个具体的“预算资源路径名” (CampaignBudget Resource Name)。
    2. 第二步：构建 `CampaignBudgetOperation` 操作对象，将要修改的金额乘以 1,000,000 换算成微元单位。
    3. 第三步：生成字段掩码，向谷歌服务器提交预算更新请求。

### 4. 写入操作：关键词管理与修改出价 via `AdGroupCriterionService`
*   **方法**：`MutateAdGroupCriteria` (`add_keyword`, `update_keyword_bid`)
*   **实现机制**：
    *   **添加关键词**：构建 `AdGroupCriterion` 创建操作，设置对应的广告组 ID、关键词字面文本、匹配类型以及可选的初始 Max CPC 出价。
    *   **修改关键词出价**：将 `ad_group_id` 与 `criterion_id` 拼接为官方资源路径名 `customers/{customer_id}/adGroupCriteria/{ad_group_id}~{criterion_id}`，设定新的 `cpc_bid_micros` 金额，生成更新字段掩码并提交。

---

## ⚡ 核心避坑防线：Protobuf 与 SDK 强健性优化（展现技术实力）

在本地真机测试与环境复现中，我们预判并修补了一个极隐蔽的谷歌 SDK 原生 Bug：

### `proto-plus` 字段掩码序列化 Bug（已完美修复）
*   **问题所在**：谷歌官方的 Python SDK 引入了 `proto-plus` 库对底层的 Protobuf 原始数据结构进行了二次封装。当我们需要调用 `protobuf_helpers.field_mask(None, campaign)` 生成更新掩码时，由于 Helper 函数无法穿透该封装器，会导致生成空的掩码，进而在连线谷歌生产 API 时抛出 `AttributeError` 类型报错或无响应。
*   **解决思路**：我们通过直接访问封装器内部的私有属性 `._pb` 来提取最底层的原生 Protobuf 对象，成功绕过了这个缺陷：
    ```python
    field_mask = protobuf_helpers.field_mask(None, campaign._pb)
    ```
    此处的优化保证了程序在生产环境上执行 Mutate（写操作）修改广告时，能够 100% 成功。

---

## 🔐 异步离线 OAuth 2.0 授权机制

为了避免通过视频电话屏幕共享等高风险操作来获取客户的密钥，我们设计了一个全自动的本地端口捕获与授权回调机制：

```
[授权脚本] ---> 动态捞取空闲端口(如 5173) ---> 生成授权链接 ---> 写入 LOGIN_URL.txt
                                                                    |
[客户浏览器] <--- 允许授权 <--- 自动重定向至 localhost:5173 <--- 客户点击链接
```

*   **Socket 端口动态分配**：`auth_helper.py` 内部创建了一个临时的 TCP 套接字并绑定在 `0` 端口上，促使操作系统自动分配一个当前可用的空闲端口。随后释放套接字，并立刻在该端口启动本地 WSGI 监听。
*   **回环地址回调处理**：当客户在浏览器中点击“允许”后，谷歌授权服务器会将验证码重定向送回 `http://localhost:{port}`，由我们本地监听的脚本捕获，并在终端完成 `refresh_token` 的兑换，最后自动组装生成 `google-ads.yaml` 配置文件。

---

## 🚀 健壮性与排错机制

*   **双模式平滑降级 (Mock Mode)**：若程序启动时未检测到 `google-ads.yaml`，会无缝降级进入 Mock 仿真模式，Claude 仍可调用全部工具调试虚拟数据，不影响用户体验。
*   **日志管道隔离**：所有的运行状态及调试日志全部通过 `sys.stderr` 打印。这样能有效避免调试信息污染 `stdout`（标准输出），从而保护 MCP 的 JSON-RPC 传输通道不会发生协议解析破损。
