@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d D:\TEF_IRN_V3\TEF_IRN_V3\llamakusi-video-pipeline
"D:\ANACONDA\envs\llamakusi_pipeline_youtube\python.exe" cli.py comment --post --limit 5 --quiet >> comment_log.txt 2>&1
