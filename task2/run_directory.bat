@echo off
chcp 65001 >nul
cd /d "%~dp0"
start "" /b pythonw phonebook2.py
