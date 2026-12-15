@echo off
chcp 65001 >nul
set PYTHONUTF8=1
call D:\ANACONDA\condabin\conda.bat activate llamakusi_pipeline_youtube
cd /d D:\TEF_IRN_V3\TEF_IRN_V3\llamakusi-video-pipeline
echo ===== %date% %time% >> auto_log.txt
python cli.py auto >> auto_log.txt 2>&1
exit /b %errorlevel%
