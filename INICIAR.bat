@echo off
rem ============================================================
rem  Visualizador de PDF - inicializador para Windows
rem
rem  Como usar: de dois cliques neste arquivo.
rem  Para abrir direto um PDF: arraste o PDF para cima deste
rem  arquivo, ou use o prompt de comando:
rem      INICIAR.bat "C:\provas\matematica.pdf"
rem
rem  Esta janela preta pode ficar minimizada enquanto você usa o
rem  aplicativo. Ela só serve para mostrar erros, se acontecerem.
rem ============================================================

setlocal EnableExtensions
chcp 65001 >nul 2>&1
cd /d "%~dp0"
title Visualizador de PDF

set "VENV_DIR=%~dp0.venv"
set "VENV_PY=%~dp0.venv\Scripts\python.exe"

:inicio
rem --- O aplicativo precisa estar nesta pasta ----------------
if not exist "%~dp0main.py" goto :sem_main

rem --- O ambiente virtual precisa existir --------------------
if not exist "%VENV_PY%" goto :sem_venv

rem --- Se veio um PDF por argumento, ele precisa existir -----
if not "%~1"=="" if not exist "%~1" goto :pdf_inexistente

rem --- As bibliotecas precisam estar instaladas --------------
"%VENV_PY%" -c "import PySide6, pymupdf" >nul 2>&1
if errorlevel 1 goto :sem_dependencias

rem --- Tudo certo: ativa o ambiente virtual e abre o app -----
rem  A ativação é só para deixar o ambiente coerente; o programa
rem  é chamado pelo caminho completo do Python do .venv de
rem  qualquer forma, então funciona mesmo se o activate falhar.
call "%VENV_DIR%\Scripts\activate.bat" >nul 2>&1

echo.
echo  Abrindo o Visualizador de PDF...
echo  (esta janela pode ficar minimizada durante o uso)
echo.

"%VENV_PY%" "%~dp0main.py" %*
set "CODIGO=%ERRORLEVEL%"

if not "%CODIGO%"=="0" goto :falha_execucao
goto :fim


rem ============================================================
rem  Mensagens de erro
rem ============================================================

:sem_main
echo.
echo  [ERRO] O arquivo main.py não foi encontrado nesta pasta.
echo.
echo  O INICIAR.bat precisa ficar na pasta principal do projeto,
echo  junto do main.py e das pastas janela, pdf e ferramentas.
echo.
goto :pausa_erro

:sem_venv
echo.
echo  [AVISO] O programa ainda não foi instalado neste computador.
echo.
echo  Falta a pasta .venv, que guarda as bibliotecas do programa
echo  (PySide6 e PyMuPDF). Ela é criada pelo instalador.
echo.
if not exist "%~dp0INSTALAR-DEPENDENCIAS.bat" goto :sem_venv_manual
echo  Posso rodar o instalador para você agora.
echo  A instalação leva de 1 a 5 minutos e precisa de internet.
echo.
choice /c SN /n /m " Instalar agora? [S/N] "
if errorlevel 2 goto :sem_venv_manual
echo.
echo  Abrindo o instalador...
call "%~dp0INSTALAR-DEPENDENCIAS.bat"
rem  Se o instalador deu certo, o .venv existe agora: abre o app.
if exist "%VENV_PY%" goto :inicio
goto :pausa_erro

:sem_venv_manual
echo.
echo  Para instalar, de dois cliques no arquivo:
echo      INSTALAR-DEPENDENCIAS.bat
echo.
echo  Ou, se preferir pelo Prompt de Comando, rode estes dois
echo  comandos nesta pasta:
echo.
echo      python -m venv .venv
echo      .venv\Scripts\python.exe -m pip install -r requirements.txt
echo.
goto :pausa_erro

:sem_dependencias
echo.
echo  [ERRO] O ambiente virtual existe, mas faltam as bibliotecas
echo  do aplicativo (PySide6 e PyMuPDF).
echo.
echo  Rode este comando nesta pasta:
echo.
echo      .venv\Scripts\python.exe -m pip install -r requirements.txt
echo.
goto :pausa_erro

:pdf_inexistente
echo.
echo  [ERRO] O arquivo PDF informado não foi encontrado:
echo.
echo      %~1
echo.
echo  Confira o caminho digitado e tente de novo.
echo.
goto :pausa_erro

:falha_execucao
echo.
echo  [ERRO] O Visualizador de PDF fechou por causa de um erro
echo  inesperado. Código de saída: %CODIGO%
echo.
echo  Os detalhes do problema aparecem nas linhas acima.
echo  Se o erro continuar, copie esse texto e envie para quem
echo  mantém o projeto.
echo.
goto :pausa_erro

:pausa_erro
echo  Pressione qualquer tecla para fechar esta janela...
pause >nul
endlocal
exit /b 1

:fim
endlocal
exit /b 0
