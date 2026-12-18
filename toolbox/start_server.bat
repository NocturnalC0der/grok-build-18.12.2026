@echo off
rem Starts the ÖBB toolbox locally. Extension popup: URL http://localhost:8765, token test
cd /d "%~dp0"
python -m pip install -q -r requirements.txt
set TAB_TOKEN=test
set MCP_TOKEN=dev
rem set APPROVAL=off   (remove "rem" to skip the phone while testing)
echo.
echo Toolbox running on http://localhost:8765  (phone: http://YOUR-IP:8765/phone?k=test)
python -m uvicorn mcp_obb_tools:app --host 0.0.0.0 --port 8765
pause
