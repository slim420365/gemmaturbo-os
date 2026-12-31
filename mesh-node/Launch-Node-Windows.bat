@echo off
setlocal
set "DIR=%~dp0"
set "MODE=%~1"
if "%MODE%"=="" set "MODE=offload"
echo Starting Gemma Node v9.14.1 (%COMPUTERNAME% - mode=%MODE%)...
python "%DIR%gemma_node_agent.py" --name "%COMPUTERNAME%" --mode "%MODE%"
pause
