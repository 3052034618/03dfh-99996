@echo off
chcp 65001 >nul
python "%~dp0price_audit_tool.py" %*
