import os
import sys
import yaml
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/adwords"]

def run_oauth_flow(client_secrets_path):
    """Runs the OAuth 2.0 flow to generate a refresh token and config."""
    try:
        # Initialize InstalledAppFlow client
        flow = InstalledAppFlow.from_client_secrets_file(
            client_secrets_path, scopes=SCOPES
        )
        
        # 1. Use standard socket library to find a free port on localhost
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(('localhost', 0))
        port = s.getsockname()[1]
        s.close()
        
        # 2. Set flow's redirect_uri explicitly to this port
        flow.redirect_uri = f"http://localhost:{port}/"
        
        # 3. Generate the final auth URL
        auth_url, _ = flow.authorization_url(
            access_type='offline',
            prompt='consent'
        )
        
        # 4. Write it to LOGIN_URL.txt
        url_file = "LOGIN_URL.txt"
        with open(url_file, "w", encoding="utf-8") as f:
            f.write(auth_url)
            
        print("*" * 60)
        print("Starting Google Ads OAuth 2.0 authorization flow...")
        print(f"Authorization URL saved to: {os.path.abspath(url_file)}")
        print("Please double-click LOGIN_URL.txt in VS Code, copy the URL and authorize.")
        print("*" * 60)

        # 5. Run the local server on the exact same port we pre-selected
        credentials = flow.run_local_server(
            host="localhost",
            port=port,
            authorization_prompt_message="Please visit this URL to authorize: {url}",
            success_message="Authorization successful! You can close this window now.",
            open_browser=False
        )


        print("\nAuthorization successful!")
        print(f"Refresh Token generated: {credentials.refresh_token[:10]}...")

        # Prompt for developer token and customer ID
        dev_token = input("\nPlease enter your Google Ads Developer Token: ").strip()
        customer_id = input("Please enter your Client Customer ID (e.g. 1234567890, numbers only): ").strip()
        manager_id = input("If this is under a Manager Account (MCC), enter Manager Account ID (otherwise leave blank): ").strip()

        # Construct google-ads.yaml structure
        config_data = {
            "developer_token": dev_token,
            "client_id": credentials.client_id,
            "client_secret": credentials.client_secret,
            "refresh_token": credentials.refresh_token,
            "use_proto_plus": True
        }

        if customer_id:
            config_data["client_customer_id"] = int(customer_id.replace("-", ""))
        if manager_id:
            config_data["login_customer_id"] = int(manager_id.replace("-", ""))

        output_path = "google-ads.yaml"
        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f, default_flow_style=False)

        print(f"\n[SUCCESS] Configuration saved to: {os.path.abspath(output_path)}")
        print("This file contains your sensitive tokens. Keep it secure and do not share it.")

    except Exception as e:
        print(f"\n[ERROR] Authorization failed: {e}", file=sys.stderr)
        print("Please ensure your Client Secrets JSON is correct and redirect URI is set to http://localhost.", file=sys.stderr)

if __name__ == "__main__":
    import glob
    
    # Auto-find client secret json in current directory
    json_files = glob.glob("*.json")
    client_secrets = [f for f in json_files if "client_secret" in f.lower() or "credentials" in f.lower()]
    
    if client_secrets:
        target_secret = client_secrets[0]
        print(f"Auto-detected client secrets file: {target_secret}")
    else:
        target_secret = input("Enter the filename/path of your client secrets JSON (e.g., client_secret.json): ").strip()

    if not os.path.exists(target_secret):
        print(f"Error: File '{target_secret}' not found. Please put it in this folder and try again.")
        sys.exit(1)
        
    run_oauth_flow(target_secret)
