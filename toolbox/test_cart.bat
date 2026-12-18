@echo off
rem Cart test: search, take the first train, put it in the ÖBB cart as "Max Mustermann". Never pays.
rem Needs start_server.bat running. To skip the phone, start the server with: set APPROVAL=off
cd /d "%~dp0"
set MCP_TOKEN=dev
python grok_agent.py --cart "Wien Hbf" "Salzburg Hbf"
pause
