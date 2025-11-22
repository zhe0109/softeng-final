@echo off
:: Self-elevate the script if not running as admin
%1 mshta vbscript:CreateObject("Shell.Application").ShellExecute("cmd.exe","/c %~s0 ::","","runas",1)(window.close)&&exit

set "ServiceName=postgresql-x64-17"
for /F "tokens=3 delims=: " %%H in ('sc query "%ServiceName%" ^| findstr "STATE"') do (
    if /I "%%H"=="RUNNING" (
        echo Service "%ServiceName%" is running. Try to STOP it...
		net stop %ServiceName%
    ) else (
        echo Service "%ServiceName%" is NOT running. Try to START it...
		net start %ServiceName%
    )
)

pause

