@echo off
rem Real end-to-end test: toolbox -> extension -> ÖBB. Needs start_server.bat running and Chrome open.
cd /d "%~dp0"
set MCP_TOKEN=dev
echo === 1 adult, Wien Hbf - Graz Hbf ===
python grok_agent.py --direct "Wien Hbf" "Graz Hbf"
echo.
echo === 2 adults, Wien Hbf - Salzburg Hbf ===
python grok_agent.py --direct2 "Wien Hbf" "Salzburg Hbf"
pause
