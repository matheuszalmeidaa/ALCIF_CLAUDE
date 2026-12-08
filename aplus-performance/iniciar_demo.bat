@echo off
REM Sobe o A+ Performance com os dados FICTICIOS de demonstracao e abre o navegador.
REM Usuarios de teste (senha Demo@2026): visualizador, sup.nordeste, reg.nnordeste, ger.g001
REM Os dados ficticios so entram com o banco vazio: nao use este arquivo depois de importar as bases reais.
cd /d %~dp0
if not exist .venv (
  python -m venv .venv
  .venv\Scripts\pip install -r requirements.txt
)
set APLUS_DEMO=1
start "" cmd /c "timeout /t 5 >nul & start http://localhost:8000"
.venv\Scripts\uvicorn app.main:app --port 8000
