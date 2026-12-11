@echo off
rem Start the ARGUS backend and frontend for local development. See scripts\dev.ps1.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\dev.ps1" %*
