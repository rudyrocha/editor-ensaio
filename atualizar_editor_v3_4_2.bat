@echo off
setlocal EnableExtensions
set "SRC=%~dp0app"
set "ROOT=D:\OFFline\Videos\@ensaio"
set "DEST=%ROOT%\_sistema\app"
set "LOG=%ROOT%\_sistema\logs"
set "CHECK=%~dp0verificar_editor_fechado.ps1"

echo ============================================================
echo Editor de Ensaios - atualizacao 3.4.2
echo ============================================================
echo Salve seu progresso no Editor antes de atualizar.
echo A atualizacao solicita o encerramento do Editor local, se estiver em execucao.
echo.
if not exist "%CHECK%" goto error_source
for %%F in (ensaio.py revisao_web.py interface.html interface.css interface.js) do (
  if not exist "%SRC%\%%F" goto error_source
)
if not exist "%DEST%\ensaio.py" goto error_dest
choice /c SN /m "Confirma encerramento do Editor, backup e atualizacao"
if errorlevel 2 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%CHECK%" -ScriptPath "%DEST%\revisao_web.py" -Encerrar
if errorlevel 1 goto error_running
if not exist "%LOG%" mkdir "%LOG%"
set "BACKUP=%LOG%\backup_app_antes_3_4_2_%RANDOM%_%RANDOM%"
mkdir "%BACKUP%" || goto error_backup
for %%F in (ensaio.py revisao_web.py interface.html interface.css interface.js) do (
  copy /Y "%DEST%\%%F" "%BACKUP%\%%F" >nul || goto error_backup
)
for %%F in (ensaio.py revisao_web.py interface.html interface.css interface.js) do (
  copy /Y "%SRC%\%%F" "%DEST%\%%F" >nul || goto rollback
)
echo.
echo Atualizacao 3.4.2 concluida.
echo Backup: "%BACKUP%"
echo Nenhum WAV, referencia, revisao ou biblioteca Python foi alterado.
pause
exit /b 0
:rollback
echo ERRO: restaurando versao anterior...
for %%F in (ensaio.py revisao_web.py interface.html interface.css interface.js) do (
  copy /Y "%BACKUP%\%%F" "%DEST%\%%F" >nul
)
pause
exit /b 2
:error_running
echo Atualizacao interrompida. Siga a orientacao acima e tente novamente.
pause
exit /b 3
:error_source
echo ERRO: extraia o ZIP inteiro, incluindo app e verificar_editor_fechado.ps1.
pause
exit /b 2
:error_dest
echo ERRO: instalacao nao encontrada em "%DEST%".
pause
exit /b 2
:error_backup
echo ERRO: falha ao criar backup; nenhuma versao nova deve ser instalada.
pause
exit /b 2
