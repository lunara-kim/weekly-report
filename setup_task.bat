@echo off
rem setup_task.bat - Register Weekly_Report_Bot in Windows Task Scheduler
rem Idempotent: deletes existing task and re-creates it
rem No admin rights required (/RL LIMITED runs as logged-on user)

setlocal

set TASK_NAME=Weekly_Report_Bot
set BAT_PATH=%~dp0run_report.bat

echo [1/3] Removing existing task (ignore if not found)...
schtasks /Delete /TN "%TASK_NAME%" /F >nul 2>&1

echo [2/3] Registering scheduled task...
schtasks /Create /TN "%TASK_NAME%" /TR "\"%BAT_PATH%\"" /SC WEEKLY /D THU /ST 16:00 /RL LIMITED /F

if %ERRORLEVEL% neq 0 (
  echo [ERROR] Task registration failed. ERRORLEVEL=%ERRORLEVEL%
  exit /b 1
)

echo [3/3] Patching StartWhenAvailable (missed-run catch-up)...
rem schtasks.exe does not expose StartWhenAvailable directly.
rem Use XML export -> PowerShell patch -> re-import.

set XML_PATH=%TEMP%\Weekly_Report_Bot.xml
schtasks /Query /TN "%TASK_NAME%" /XML ONE > "%XML_PATH%"
if %ERRORLEVEL% neq 0 (
  echo [ERROR] XML export failed
  exit /b 1
)

powershell -NoProfile -Command "$xml = [xml](Get-Content '%XML_PATH%' -Encoding UTF8); $ns = 'http://schemas.microsoft.com/windows/2004/02/mit/task'; $settings = $xml.Task.Settings; if ($settings.StartWhenAvailable) { $settings.StartWhenAvailable = 'true' } else { $el = $xml.CreateElement('StartWhenAvailable', $ns); $el.InnerText = 'true'; $settings.AppendChild($el) | Out-Null }; $xml.Save('%XML_PATH%')"
if %ERRORLEVEL% neq 0 (
  echo [ERROR] XML patch failed
  exit /b 1
)

schtasks /Delete /TN "%TASK_NAME%" /F >nul 2>&1
schtasks /Create /TN "%TASK_NAME%" /XML "%XML_PATH%" /F
if %ERRORLEVEL% neq 0 (
  echo [ERROR] XML re-import failed
  exit /b 1
)

del "%XML_PATH%" >nul 2>&1

echo.
echo [OK] Task registered successfully:
echo   Task name : %TASK_NAME%
echo   Executable: %BAT_PATH%
echo   Schedule  : Every Thursday 16:00 KST
echo   Run level : LIMITED (no admin required)
echo   Missed run: StartWhenAvailable=true
echo.
echo [NOTE] Before unattended run, register credentials once manually:
echo   python main.py --dry-run
echo.

endlocal
exit /b 0
