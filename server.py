import os
import sys
import logging
from mcp.server.fastmcp import FastMCP

# 初始化日志输出系统
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("google-ads-mcp")

# 初始化 MCP 框架，向 Claude 注册服务器名称
mcp = FastMCP("Google Ads Manager")

# 定义配置文件名（真人模式需要用它）
CONFIG_FILE = "google-ads.yaml"

# 检查是否启动【Mock仿真模式】（如果找不到配置文件，或者环境变量强制指定，则为 True）
IS_MOCK_MODE = not os.path.exists(CONFIG_FILE) or os.getenv("MOCK_MODE", "false").lower() == "true"

# 在内存中模拟的谷歌广告数据库（用于假人测试模式）
MOCK_CAMPAIGNS = {
    "1001": {"id": "1001", "name": "Summer Promo Search Campaign", "status": "ENABLED", "budget_amount": 50.0, "clicks": 240, "impressions": 5000, "conversions": 12, "cost": 48.5},
    "1002": {"id": "1002", "name": "SaaS Growth App Ads", "status": "ENABLED", "budget_amount": 80.0, "clicks": 410, "impressions": 12000, "conversions": 0, "cost": 75.2},
    "1003": {"id": "1003", "name": "Winter Clearance Shopping", "status": "PAUSED", "budget_amount": 30.0, "clicks": 0, "impressions": 0, "conversions": 0, "cost": 0.0},
    "1004": {"id": "1004", "name": "Brand Keywords Protection", "status": "ENABLED", "budget_amount": 10.0, "clicks": 95, "impressions": 1500, "conversions": 8, "cost": 9.8}
}

MOCK_AD_GROUPS = {
    "2001": {"id": "2001", "campaign_id": "1001", "name": "T-Shirts Promo", "status": "ENABLED"},
    "2002": {"id": "2002", "campaign_id": "1001", "name": "Swimwear Promo", "status": "ENABLED"},
    "2003": {"id": "2003", "campaign_id": "1002", "name": "Core Platform Signups", "status": "ENABLED"},
    "2004": {"id": "2004", "campaign_id": "1004", "name": "Brand Keywords Exact", "status": "ENABLED"}
}

MOCK_KEYWORDS = {
    "3001": {"id": "3001", "ad_group_id": "2001", "text": "summer t-shirts", "match_type": "PHRASE", "status": "ENABLED", "cpc_bid": 1.5, "clicks": 180, "impressions": 3000, "conversions": 10},
    "3002": {"id": "3002", "ad_group_id": "2001", "text": "cheap clothing online", "match_type": "BROAD", "status": "ENABLED", "cpc_bid": 0.8, "clicks": 60, "impressions": 2000, "conversions": 2},
    "3003": {"id": "3003", "ad_group_id": "2003", "text": "saas growth tools", "match_type": "EXACT", "status": "ENABLED", "cpc_bid": 3.0, "clicks": 410, "impressions": 12000, "conversions": 0},
    "3004": {"id": "3004", "ad_group_id": "2004", "text": "my brand name", "match_type": "EXACT", "status": "ENABLED", "cpc_bid": 0.5, "clicks": 95, "impressions": 1500, "conversions": 8}
}

if IS_MOCK_MODE:
    logger.info("************************************************************")
    logger.info(" 正在运行在 [Mock仿真模式] (未检测到 google-ads.yaml) ")
    logger.info("************************************************************")
else:
    logger.info("检测到 google-ads.yaml，正在初始化 Google Ads 真实生产 SDK...")
    try:
        from google.ads.googleads.client import GoogleAdsClient
        from google.api_core import protobuf_helpers
        google_client = GoogleAdsClient.load_from_storage(CONFIG_FILE)
        logger.info("Google Ads SDK 初始化成功！")
    except Exception as e:
        logger.error(f"加载 Google Ads SDK 失败: {e}. 自动降级回 Mock 仿真模式。")
        IS_MOCK_MODE = True


def get_customer_id_from_yaml() -> str:
    """从 yaml 配置文件中安全读取客户子账号 ID"""
    import yaml
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            yaml_config = yaml.safe_load(f)
        return str(yaml_config.get("client_customer_id", "")).replace("-", "")
    except Exception as e:
        logger.error(f"读取 client_customer_id 失败: {e}")
        return ""

# =====================================================================
# 1. 广告活动管理
# =====================================================================

@mcp.tool()
def get_campaigns() -> str:
    """Retrieve all Google Ads campaigns with their ID, name, status, daily budget, and basic performance metrics."""
    if IS_MOCK_MODE:
        result = ["=== [MOCK MODE] Campaign Performance Report ==="]
        for c_id, c in MOCK_CAMPAIGNS.items():
            result.append(
                f"- ID: {c['id']} | Name: {c['name']}\n"
                f"  Status: {c['status']} | Daily Budget: ${c['budget_amount']:.2f}\n"
                f"  Impressions: {c['impressions']} | Clicks: {c['clicks']} | Conversions: {c['conversions']} | Spend: ${c['cost']:.2f}"
            )
        return "\n\n".join(result)
    else:
        try:
            client = GoogleAdsClient.load_from_storage(CONFIG_FILE)
            googleads_service = client.get_service("GoogleAdsService")
            customer_id = get_customer_id_from_yaml()
            
            query = """
                SELECT 
                    campaign.id, 
                    campaign.name, 
                    campaign.status, 
                    campaign_budget.amount_micros, 
                    metrics.clicks, 
                    metrics.impressions, 
                    metrics.conversions,
                    metrics.cost_micros
                FROM campaign 
                WHERE campaign.status != 'REMOVED'
            """
            response = googleads_service.search(customer_id=customer_id, query=query)
            result = [f"=== Campaign Performance Report (Account: {customer_id}) ==="]
            
            count = 0
            for row in response:
                count += 1
                c = row.campaign
                budget_micros = row.campaign_budget.amount_micros
                budget_amount = budget_micros / 1000000.0 if budget_micros else 0.0
                cost_amount = row.metrics.cost_micros / 1000000.0 if row.metrics.cost_micros else 0.0
                
                result.append(
                    f"- ID: {c.id} | Name: {c.name}\n"
                    f"  Status: {c.status.name} | Daily Budget: ${budget_amount:.2f}\n"
                    f"  Impressions: {row.metrics.impressions} | Clicks: {row.metrics.clicks} | Conversions: {row.metrics.conversions} | Spend: ${cost_amount:.2f}"
                )
                
            if count == 0:
                return "No campaigns found in this Google Ads account."
            return "\n\n".join(result)
        except Exception as e:
            return f"Error connecting to Google Ads API: {e}"


@mcp.tool()
def update_campaign_status(campaign_id: str, status: str) -> str:
    """Update campaign status. The status parameter must be either 'ENABLED' or 'PAUSED'."""
    status_upper = status.upper()
    if status_upper not in ["ENABLED", "PAUSED"]:
        return "ERROR: Status must be either 'ENABLED' or 'PAUSED'."
        
    if IS_MOCK_MODE:
        if campaign_id in MOCK_CAMPAIGNS:
            MOCK_CAMPAIGNS[campaign_id]["status"] = status_upper
            return f"[MOCK MODE] SUCCESS: Campaign '{MOCK_CAMPAIGNS[campaign_id]['name']}' (ID: {campaign_id}) status updated to {status_upper}."
        else:
            return f"[MOCK MODE] ERROR: Campaign ID '{campaign_id}' not found."
    else:
        try:
            client = GoogleAdsClient.load_from_storage(CONFIG_FILE)
            campaign_service = client.get_service("CampaignService")
            customer_id = get_customer_id_from_yaml()
            
            campaign_operation = client.get_type("CampaignOperation")
            campaign = campaign_operation.update
            campaign.resource_name = campaign_service.campaign_path(customer_id, campaign_id)
            
            if status_upper == "ENABLED":
                campaign.status = client.enums.CampaignStatusEnum.ENABLED
            else:
                campaign.status = client.enums.CampaignStatusEnum.PAUSED
                
            field_mask = protobuf_helpers.field_mask(None, campaign._pb)
            client.copy_from(campaign_operation.update_mask, field_mask)
            
            response = campaign_service.mutate_campaigns(
                customer_id=customer_id,
                operations=[campaign_operation]
            )
            updated_resource = response.results[0].resource_name
            return f"SUCCESS: Campaign (ID: {campaign_id}) status set to {status_upper}. Resource name: {updated_resource}."
        except Exception as e:
            return f"Error modifying campaign status: {e}"


@mcp.tool()
def set_campaign_budget(campaign_id: str, new_budget_amount: float) -> str:
    """Update the daily budget of a campaign. Specify new_budget_amount in USD (e.g. 50.0)."""
    if IS_MOCK_MODE:
        if campaign_id in MOCK_CAMPAIGNS:
            old_budget = MOCK_CAMPAIGNS[campaign_id]["budget_amount"]
            MOCK_CAMPAIGNS[campaign_id]["budget_amount"] = new_budget_amount
            return f"[MOCK MODE] SUCCESS: Updated Campaign '{MOCK_CAMPAIGNS[campaign_id]['name']}' (ID: {campaign_id}) budget from ${old_budget:.2f} to ${new_budget_amount:.2f}."
        else:
            return f"[MOCK MODE] ERROR: Campaign ID '{campaign_id}' not found."
    else:
        try:
            client = GoogleAdsClient.load_from_storage(CONFIG_FILE)
            budget_service = client.get_service("CampaignBudgetService")
            customer_id = get_customer_id_from_yaml()
            
            # 查出这个广告活动绑定了哪个预算资源
            query_service = client.get_service("GoogleAdsService")
            query = f"SELECT campaign.campaign_budget FROM campaign WHERE campaign.id = {campaign_id}"
            response = query_service.search(customer_id=customer_id, query=query)
            
            budget_resource_name = None
            for row in response:
                budget_resource_name = row.campaign.campaign_budget
                break
                
            if not budget_resource_name:
                return f"ERROR: Could not find campaign budget resource for Campaign ID {campaign_id}."
                
            budget_operation = client.get_type("CampaignBudgetOperation")
            campaign_budget = budget_operation.update
            campaign_budget.resource_name = budget_resource_name
            campaign_budget.amount_micros = int(new_budget_amount * 1000000)
            
            field_mask = protobuf_helpers.field_mask(None, campaign_budget._pb)
            client.copy_from(budget_operation.update_mask, field_mask)
            
            response = budget_service.mutate_campaign_budgets(
                customer_id=customer_id,
                operations=[budget_operation]
            )
            return f"SUCCESS: Campaign (ID: {campaign_id}) daily budget successfully updated to ${new_budget_amount:.2f}."
        except Exception as e:
            return f"Error executing budget mutation: {e}"

# =====================================================================
# 2. 广告组管理
# =====================================================================

@mcp.tool()
def get_ad_groups() -> str:
    """Retrieve all Google Ads ad groups with their IDs, names, status, and associated Campaign IDs."""
    if IS_MOCK_MODE:
        result = ["=== [MOCK MODE] Ad Groups Report ==="]
        for ag_id, ag in MOCK_AD_GROUPS.items():
            camp_name = MOCK_CAMPAIGNS.get(ag["campaign_id"], {}).get("name", "Unknown Campaign")
            result.append(
                f"- Ad Group ID: {ag['id']} | Name: {ag['name']}\n"
                f"  Status: {ag['status']} | Campaign ID: {ag['campaign_id']} ({camp_name})"
            )
        return "\n\n".join(result)
    else:
        try:
            client = GoogleAdsClient.load_from_storage(CONFIG_FILE)
            googleads_service = client.get_service("GoogleAdsService")
            customer_id = get_customer_id_from_yaml()
            
            query = """
                SELECT 
                    ad_group.id, 
                    ad_group.name, 
                    ad_group.status, 
                    campaign.id, 
                    campaign.name 
                FROM ad_group 
                WHERE ad_group.status != 'REMOVED'
            """
            response = googleads_service.search(customer_id=customer_id, query=query)
            result = [f"=== Ad Groups Report (Account: {customer_id}) ==="]
            
            count = 0
            for row in response:
                count += 1
                ag = row.ad_group
                result.append(
                    f"- Ad Group ID: {ag.id} | Name: {ag.name}\n"
                    f"  Status: {ag.status.name} | Campaign ID: {row.campaign.id} ({row.campaign.name})"
                )
                
            if count == 0:
                return "No ad groups found in this Google Ads account."
            return "\n\n".join(result)
        except Exception as e:
            return f"Error retrieving ad groups: {e}"

# =====================================================================
# 3. 关键词管理与出价
# =====================================================================

@mcp.tool()
def get_keywords(ad_group_id: str = None) -> str:
    """Retrieve keywords and their performance metrics. Optionally filter by ad_group_id."""
    if IS_MOCK_MODE:
        result = ["=== [MOCK MODE] Keywords Performance Report ==="]
        for kw_id, kw in MOCK_KEYWORDS.items():
            if ad_group_id and kw["ad_group_id"] != ad_group_id:
                continue
            ag_name = MOCK_AD_GROUPS.get(kw["ad_group_id"], {}).get("name", "Unknown Ad Group")
            result.append(
                f"- Keyword ID: {kw['id']} | Text: \"{kw['text']}\" ({kw['match_type']})\n"
                f"  Status: {kw['status']} | Max CPC Bid: ${kw['cpc_bid']:.2f} | Ad Group: {ag_name}\n"
                f"  Impressions: {kw['impressions']} | Clicks: {kw['clicks']} | Conversions: {kw['conversions']}"
            )
        return "\n\n".join(result)
    else:
        try:
            client = GoogleAdsClient.load_from_storage(CONFIG_FILE)
            googleads_service = client.get_service("GoogleAdsService")
            customer_id = get_customer_id_from_yaml()
            
            # Query from keyword_view which joins keyword data with performance metrics
            query = """
                SELECT 
                    ad_group.id,
                    ad_group.name,
                    ad_group_criterion.criterion_id, 
                    ad_group_criterion.keyword.text, 
                    ad_group_criterion.keyword.match_type, 
                    ad_group_criterion.status,
                    ad_group_criterion.cpc_bid_micros,
                    metrics.impressions, 
                    metrics.clicks, 
                    metrics.conversions
                FROM keyword_view 
                WHERE ad_group_criterion.status != 'REMOVED'
            """
            if ad_group_id:
                query += f" AND ad_group.id = {ad_group_id}"
                
            response = googleads_service.search(customer_id=customer_id, query=query)
            result = [f"=== Keywords Report (Account: {customer_id}) ==="]
            
            count = 0
            for row in response:
                count += 1
                criterion = row.ad_group_criterion
                kw_text = criterion.keyword.text
                kw_match = criterion.keyword.match_type.name
                cpc_bid = criterion.cpc_bid_micros / 1000000.0 if criterion.cpc_bid_micros else 0.0
                
                result.append(
                    f"- Keyword ID: {criterion.criterion_id} | Text: \"{kw_text}\" ({kw_match})\n"
                    f"  Status: {criterion.status.name} | Max CPC Bid: ${cpc_bid:.2f} | Ad Group: {row.ad_group.name} (ID: {row.ad_group.id})\n"
                    f"  Impressions: {row.metrics.impressions} | Clicks: {row.metrics.clicks} | Conversions: {row.metrics.conversions}"
                )
                
            if count == 0:
                return "No keywords found matching the query."
            return "\n\n".join(result)
        except Exception as e:
            return f"Error retrieving keywords: {e}"


@mcp.tool()
def add_keyword(ad_group_id: str, keyword_text: str, match_type: str = "BROAD", cpc_bid: float = None) -> str:
    """Add a new keyword to an ad group. match_type must be 'BROAD', 'PHRASE', or 'EXACT'. cpc_bid is optional (in USD)."""
    match_type_upper = match_type.upper()
    if match_type_upper not in ["BROAD", "PHRASE", "EXACT"]:
        return "ERROR: Match type must be 'BROAD', 'PHRASE', or 'EXACT'."
        
    if IS_MOCK_MODE:
        if ad_group_id not in MOCK_AD_GROUPS:
            return f"[MOCK MODE] ERROR: Ad Group ID '{ad_group_id}' not found."
            
        new_id = str(max([int(k) for k in MOCK_KEYWORDS.keys()]) + 1)
        bid = cpc_bid if cpc_bid else 1.0
        MOCK_KEYWORDS[new_id] = {
            "id": new_id,
            "ad_group_id": ad_group_id,
            "text": keyword_text,
            "match_type": match_type_upper,
            "status": "ENABLED",
            "cpc_bid": bid,
            "clicks": 0,
            "impressions": 0,
            "conversions": 0
        }
        return f"[MOCK MODE] SUCCESS: Added keyword \"{keyword_text}\" ({match_type_upper}) to Ad Group '{MOCK_AD_GROUPS[ad_group_id]['name']}' with Max CPC ${bid:.2f}. New Keyword ID: {new_id}."
    else:
        try:
            client = GoogleAdsClient.load_from_storage(CONFIG_FILE)
            ad_group_criterion_service = client.get_service("AdGroupCriterionService")
            customer_id = get_customer_id_from_yaml()
            
            ad_group_criterion = client.get_type("AdGroupCriterion")
            # Set ad group reference
            ad_group_criterion.ad_group = client.get_service("GoogleAdsService").ad_group_path(customer_id, ad_group_id)
            ad_group_criterion.status = client.enums.AdGroupCriterionStatusEnum.ENABLED
            
            # Configure keyword properties
            ad_group_criterion.keyword.text = keyword_text
            ad_group_criterion.keyword.match_type = getattr(client.enums.KeywordMatchTypeEnum, match_type_upper)
            
            # Set optional CPC bid
            if cpc_bid is not None:
                ad_group_criterion.cpc_bid_micros = int(cpc_bid * 1000000)
                
            operation = client.get_type("AdGroupCriterionOperation")
            client.copy_from(operation.create, ad_group_criterion)
            
            response = ad_group_criterion_service.mutate_ad_group_criteria(
                customer_id=customer_id,
                operations=[operation]
            )
            created_resource = response.results[0].resource_name
            return f"SUCCESS: Added keyword \"{keyword_text}\" ({match_type_upper}) to Ad Group ID {ad_group_id}. Resource: {created_resource}."
        except Exception as e:
            return f"Error adding keyword: {e}"


@mcp.tool()
def update_keyword_bid(ad_group_id: str, criterion_id: str, new_bid_amount: float) -> str:
    """Update the Max CPC bid limit for a specific keyword in an ad group."""
    if IS_MOCK_MODE:
        found_key = None
        for kw_id, kw in MOCK_KEYWORDS.items():
            if kw["ad_group_id"] == ad_group_id and kw["id"] == criterion_id:
                found_key = kw_id
                break
                
        if found_key:
            old_bid = MOCK_KEYWORDS[found_key]["cpc_bid"]
            MOCK_KEYWORDS[found_key]["cpc_bid"] = new_bid_amount
            return f"[MOCK MODE] SUCCESS: Updated bid for keyword \"{MOCK_KEYWORDS[found_key]['text']}\" from ${old_bid:.2f} to ${new_bid_amount:.2f}."
        else:
            return f"[MOCK MODE] ERROR: Keyword with ID '{criterion_id}' in Ad Group '{ad_group_id}' not found."
    else:
        try:
            client = GoogleAdsClient.load_from_storage(CONFIG_FILE)
            ad_group_criterion_service = client.get_service("AdGroupCriterionService")
            customer_id = get_customer_id_from_yaml()
            
            # Generate target resource path
            criterion_resource_name = f"customers/{customer_id}/adGroupCriteria/{ad_group_id}~{criterion_id}"
            
            operation = client.get_type("AdGroupCriterionOperation")
            criterion = operation.update
            criterion.resource_name = criterion_resource_name
            criterion.cpc_bid_micros = int(new_bid_amount * 1000000)
            
            field_mask = protobuf_helpers.field_mask(None, criterion._pb)
            client.copy_from(operation.update_mask, field_mask)
            
            response = ad_group_criterion_service.mutate_ad_group_criteria(
                customer_id=customer_id,
                operations=[operation]
            )
            return f"SUCCESS: Keyword Max CPC bid updated to ${new_bid_amount:.2f} for resource {response.results[0].resource_name}."
        except Exception as e:
            return f"Error updating keyword bid: {e}"

# =====================================================================
# 启动 MCP 服务
# =====================================================================
if __name__ == "__main__":
    mcp.run()
