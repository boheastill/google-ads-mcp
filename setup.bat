@echo off
:: 编码设置为 UTF-8，防止中文路径或提示乱码
chcp 65001 >nul

echo ===================================================
echo  Google Ads MCP Server - Windows Auto Setup
echo ===================================================
echo.

:: 步骤 1: 自动安装依赖
echo [Step 1/3] Installing required Python libraries...
python -m pip install --upgrade pip
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo.
    echo ❌ ERROR: Failed to install Python dependencies. 
    echo Please ensure Python is installed and added to your system PATH.
    echo.
    pause
    exit /b
)
echo.
echo ✅ Dependencies installed successfully!
echo.

:: 步骤 2: 启动 OAuth 验证流程
echo [Step 2/3] Starting Google Ads OAuth flow...
echo.
echo 💡 INSTRUCTION: A browser window will open shortly. 
echo 1. Log in to your Google Ads Manager account.
echo 2. Click "Allow" to grant permissions.
echo 3. Return to this command window to enter your Dev Token.
echo.
pause
python auth_helper.py
if %errorlevel% neq 0 (
    echo.
    echo ❌ ERROR: OAuth flow failed or was interrupted.
    echo.
    pause
    exit /b
)
echo.
echo ✅ Google Ads credentials successfully configured!
echo.

:: 步骤 3: 自动打开 Claude 配置文件夹方便修改
echo [Step 3/3] Opening Claude Desktop config directory...
echo.
echo 💡 INSTRUCTION: 
echo 1. Edit 'claude_desktop_config.json' inside the folder that just opened.
echo 2. Paste the JSON block from the README.md.
echo 3. Restart Claude Desktop.
echo.
explorer %APPDATA%\Claude
echo.
echo ===================================================
echo  Setup Completed! Enjoy your Google Ads MCP Server.
echo ===================================================
echo.
pause
