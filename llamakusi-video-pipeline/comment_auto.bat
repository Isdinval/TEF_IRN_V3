@echo off
cd /d D:\TEF_IRN_V3\TEF_IRN_V3\llamakusi-video-pipeline
echo ===== %date% %time% >> comment_log.txt
"D:\ANACONDA\envs\llamakusi_pipeline_youtube\python.exe" cli.py comment --post --limit 5 >> comment_log.txt 2>&1