# Google Ads MCP Server: Technical Architecture & Spec

This document details the software architecture, SDK integrations, and implementation guardrails of the custom Python-based Google Ads MCP (Model Context Protocol) Server designed for Claude Desktop.

---

## 📐 System Architecture Overview

The server acts as a local stdio-based middleware bridge between Anthropic's Claude Desktop client and Google's production Ads API.

```
+-------------------+             +-----------------------+             +-----------------+
|  Claude Desktop   |  <--stdio-->|  Python MCP Server    |  <--gRPC--> |  Google Ads API |
|   (Chat Client)   |  (JSON-RPC) |  (FastMCP Middleware) |  (SSL/TLS)  | (Google Cloud)  |
+-------------------+             +-----------------------+             +-----------------+
                                              ^
                                              | Reads credentials
                                  +-----------------------+
                                  |   google-ads.yaml     |
                                  +-----------------------+
```

---

## 🛠️ Deep Dive: Google Ads API Integration & Mutation Services

To support both read queries and write mutations (which standard open-source servers lack), our server interfaces with four Google Ads API services:

### 1. Read Operations: `GoogleAdsService`
*   **Method**: `Search`
*   **Queries**:
    *   **Campaigns (`get_campaigns`)**: Queries campaign metrics (clicks, impressions, conversions, cost) along with IDs, names, status, and budget.
    *   **Ad Groups (`get_ad_groups`)**: Queries ad group IDs, names, status, and associated campaign references.
    *   **Keywords (`get_keywords`)**: Queries keyword details (ID, text, match type, status, current Max CPC bid) and performance metrics by querying the **`keyword_view`** resource.
*   **Unit Conversion**: Google Ads API returns money metrics in **micros** (1 USD = 1,000,000 micros). The server handles float division automatically to output standard decimal currencies.

### 2. Write Operation: Modifying Campaign Status via `CampaignService`
*   **Method**: `MutateCampaigns` (`update_campaign_status`)
*   **Implementation**: 
    1. Translates user-provided plain ID into Google's resource path namespace: `customers/{customer_id}/campaigns/{campaign_id}`.
    2. Constructs a `CampaignOperation` with status set to `CampaignStatusEnum.PAUSED` or `CampaignStatusEnum.ENABLED`.
    3. Builds and applies a field mask dynamically to notify Google to only update the status field.

### 3. Write Operation: Changing Budget via `CampaignBudgetService`
*   **Method**: `MutateCampaignBudgets` (`set_campaign_budget`)
*   **Implementation**:
    1. First queries `GoogleAdsService` to find the exact `campaign_budget` resource name linked to the specific campaign ID.
    2. Constructs a `CampaignBudgetOperation` with `amount_micros` set to the new amount multiplied by 1,000,000.
    3. Generates a field mask and commits the budget mutation.

### 4. Write Operations: Keyword Management via `AdGroupCriterionService`
*   **Method**: `MutateAdGroupCriteria` (`add_keyword`, `update_keyword_bid`)
*   **Implementation**:
    *   **Adding Keywords**: Creates an `AdGroupCriterion` representing a keyword with specified match type (`BROAD`, `PHRASE`, `EXACT`), status `ENABLED`, and optional `cpc_bid_micros` (Max CPC limit).
    *   **Modifying Bids**: Takes `ad_group_id` and `criterion_id` to build the resource name `customers/{customer_id}/adGroupCriteria/{ad_group_id}~{criterion_id}`, updates the `cpc_bid_micros` value, generates a field mask for `cpc_bid_micros`, and posts the mutation.

---

## ⚡ Critical Protobuf & SDK Guardrails (Why our solution is robust)

During local environment verification, we implemented a critical patch to prevent runtime crashes when modifying ads:

### The `proto-plus` Field Mask Bug (Solved)
*   **The Problem**: Google Ads Python Client uses `proto-plus` to wrap raw protobuf messages. When generating a field mask using `protobuf_helpers.field_mask(None, campaign)`, the helper is unable to inspect the wrapper class, resulting in an `AttributeError` or empty mask upon calling Google's serialization engine.
*   **Our Solution**: We bypass the wrapper by accessing the underlying protobuf message object directly using the private `._pb` property:
    ```python
    field_mask = protobuf_helpers.field_mask(None, campaign._pb)
    ```
    This ensures the update mask is generated correctly, preventing silent fail errors in production.

---

## 🔐 Secure Asynchronous OAuth Flow

To avoid having developers connect via live screen sharing (which exposes client credentials), we built an automated local callback listener.

```
[Local Script] ---> Finds free port (e.g. 5173) ---> Generates OAuth URL ---> Saves to LOGIN_URL.txt
                                                                                      |
[User Browser] <--- Consent Granted <--- Redirects to localhost:5173 <--- User clicks link
```

*   **Socket Port Allocation**: `auth_helper.py` binds a temporary TCP socket on port `0` to dynamically acquire a free port from the OS, then terminates the socket and hosts a local WSGI server on that port.
*   **Local Redirect Handling**: Google's OAuth server redirects the authorization code back to `http://localhost:{port}`, where our local script captures it, exchanges it for a permanent `refresh_token`, and auto-generates the `google-ads.yaml` config file.

---

## 🚀 Execution & Logging Guardrails

*   **Mock Fallback Mode**: If `google-ads.yaml` is missing, the server automatically boots in a simulated mock database mode. This allows Claude Desktop to load and test all tools in a risk-free environment.
*   **Logging**: Fully structured logs are printed to stderr, allowing Claude Desktop to capture diagnostic paths without corrupting the stdio JSON-RPC payload on stdout.
