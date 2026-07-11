# Developer Notes: Google Ads MCP Server Integration & Lessons Learned

This document records the key technical discoveries, Google Ads SDK workarounds, local OAuth callback mechanisms, and GCP consent screen quirks resolved during the development of this Google Ads MCP Server.

---

## 🛠️ 1. Google Ads Python SDK Protobuf Field Mask Update Bug

When performing write mutations on Google Ads (e.g., pausing campaigns, updating daily budgets, modifying keyword CPC bids), you must submit an update field mask to tell Google which fields to update.

### ❌ The Issue:
Using the SDK's built-in `protobuf_helpers.field_mask(None, campaign)` on a modified campaign object returns an empty mask. This happens because the Google Ads Python Client wraps raw Protobuf objects inside a `proto-plus` wrapper, which the helper function cannot inspect, resulting in silent failures or `AttributeError` exceptions upon serialization.

### 🔑 The Solution:
We bypass the `proto-plus` wrapper by accessing the private `._pb` property, exposing the underlying raw Protobuf message directly:
```python
field_mask = protobuf_helpers.field_mask(None, campaign._pb)
```
This ensures that all mutation calls (pausing, budgets, bidding updates) serialize successfully and update campaign status properly in production.

---

## 🔐 2. Local OAuth 2.0 Loop via Dynamic Socket Port

To preserve client privacy and eliminate the need for real-time video screen-sharing (which clients find tedious and risky), we designed an automated, local loopback redirect handler.

### ⚙️ How it Works:
1.  **Dynamic Port Allocation**: `auth_helper.py` opens a TCP socket bound to port `0`. The operating system automatically allocates a free ephemeral port (e.g., 5173). The script records this port and immediately releases the socket.
2.  **WSGI Server Callback**: A local Python `wsgiref.simple_server` is launched on that specific port.
3.  **Automatic Capture**: After the client clicks "Allow" in their browser, Google redirects the authorization code back to `http://localhost:{port}`, where our WSGI handler automatically captures it from the HTTP query parameters.
4.  **Automatic Configuration**: The script exchanges the code for a permanent `refresh_token` and automatically writes the final `google-ads.yaml` config file. The client completes this flow locally in under 2 minutes.

---

## 🚫 3. GCP OAuth Consent Screen Testing Mode Blocker

### ❌ The Issue:
When a GCP project is in "Testing" mode, any Google Account trying to run the OAuth flow that is not explicitly whitelisted by the GCP project owner will throw the following blocker:
> **Error 403: access_denied / This app hasn't completed verification**

### 🔑 The Solution:
1.  Navigate to the **Google Cloud Console**.
2.  Go to **Google Auth Platform** -> **Audience** (or OAuth Consent Screen).
3.  Under **Test Users**, click **"+ ADD USERS"**, enter the Google Account email address to be used for Ads management, and save.

---

## ⚡ 4. Stdio JSON-RPC Stream Isolation in FastMCP

MCP servers running in stdio mode utilize `stdout` as the dedicated transport layer for JSON-RPC messages.

### ❌ The Issue:
Any standard `print()` statements or third-party SDK informational logs sent to `stdout` will pollute the JSON stream, causing the client's parser (Claude Desktop) to crash and fail to load the MCP server.

### 🔑 The Solution:
Configure Python's `logging` library to explicitly direct all logging outputs to standard error (`sys.stderr`):
```python
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s", stream=sys.stderr)
```
This isolates debug diagnostics to `stderr` while keeping `stdout` completely clean for JSON-RPC message exchange.

---

## 📐 5. A4 PDF Print Template Styling

When printing technical markdown documents to A4 PDF using Headless Chromium, high-resolution screenshots often break layouts by clipping on margins, and Chinese characters can render as square question marks ("tofu blocks").

### 🔑 The Solution:
1.  **CSS Constraints**: Applied `max-width: 100%; height: auto; object-fit: contain;` to all image nodes to force screenshots to auto-scale inside the A4 printing viewport.
2.  **CJK Fonts Infusion**: Installed `noto-fonts` and `noto-fonts-cjk-sans` packages in the Nix develop environment and whitelisted them in the Fontconfig path, ensuring Noto Sans SC Chinese characters compile smoothly without grid box bugs.
