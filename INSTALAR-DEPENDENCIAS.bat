@echo off
rem ============================================================
rem  Visualizador de PDF - INSTALACAO DAS DEPENDENCIAS
rem
rem  Rode este arquivo UMA VEZ, antes de usar o programa.
rem  Para isso: de dois cliques neste arquivo.
rem
rem  O que ele faz:
rem    1. Confere os arquivos do projeto
rem    2. Procura o Python instalado no computador
rem    3. Cria a pasta .venv dentro do projeto
rem    4. Baixa e instala PySide6 e PyMuPDF dentro dessa pasta
rem ============================================================

setlocal EnableExtensions
chcp 65001 >nul 2>&1
cd /d "%~dp0"
title Instalar dependencias - Visualizador de PDF

echo.
echo  ==========================================================
echo   VISUALIZADOR DE PDF - INSTALACAO DAS DEPENDENCIAS
echo  ==========================================================
echo.
echo   Este passo e necessario apenas UMA VEZ.
echo   Ele cria a pasta .venv e baixa as bibliotecas do programa.
echo.
echo   A instalacao pode levar de 1 a 5 minutos, dependendo da
echo   velocidade da sua internet. Aguarde sem fechar a janela.
echo.

echo  [1/4] Conferindo os arquivos do projeto...
if not exist "%~dp0main.py" goto :sem_main
if not exist "%~dp0requirements.txt" goto :sem_requirements
echo        ok
echo.

echo  [2/4] Procurando o Python no computador...
set "PY="
py -3 -c "import sys" >nul 2>&1
if not errorlevel 1 goto :py_lancador
python -c "import sys" >nul 2>&1
if not errorlevel 1 goto :py_python
python3 -c "import sys" >nul 2>&1
if not errorlevel 1 goto :py_python3
goto :sem_python

:py_lancador
set "PY=py -3"
goto :py_ok

:py_python
set "PY=python"
goto :py_ok

:py_python3
set "PY=python3"

:py_ok
%PY% -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 10) else 1)" >nul 2>&1
if errorlevel 1 goto :python_antigo
echo        encontrado:
%PY% -c "import sys; print('         Python', sys.version.split()[0], 'em', sys.executable)"
echo.

echo  [3/4] Criando o ambiente virtual .venv...
if exist "%~dp0.venv\Scripts\python.exe" goto :venv_pronto

if not exist "%~dp0.venv" goto :venv_criar
echo        limpando uma pasta .venv incompleta de tentativa anterior...
rmdir /s /q "%~dp0.venv" >nul 2>&1
if exist "%~dp0.venv" goto :falha_venv_ocupada

:venv_criar
%PY% -m venv "%~dp0.venv"
if errorlevel 1 goto :falha_venv
echo        criado
goto :venv_fim

:venv_pronto
echo        ja existia (vou aproveitar e so completar)

:venv_fim
if not exist "%~dp0.venv\Scripts\python.exe" goto :falha_venv
echo.

echo  [4/4] Baixando e instalando as bibliotecas...
echo        (e aqui que demora; o texto abaixo e o pip trabalhando)
echo.
"%~dp0.venv\Scripts\python.exe" -m pip install --upgrade pip --disable-pip-version-check --quiet --quiet
"%~dp0.venv\Scripts\python.exe" -m pip install -r "%~dp0requirements.txt" --disable-pip-version-check
if errorlevel 1 goto :falha_pip
echo.

echo  Conferindo se ficou tudo no lugar...
"%~dp0.venv\Scripts\python.exe" -c "import PySide6, pymupdf" >nul 2>&1
if errorlevel 1 goto :falha_verificacao

echo.
echo  ==========================================================
echo   INSTALACAO CONCLUIDA COM SUCESSO!
echo  ==========================================================
echo.
echo   Agora abra o programa com dois cliques em:
echo       INICIAR.bat
echo.
echo   Voce nao precisa rodar este instalador de novo.
echo.
choice /c SN /n /m " Abrir o Visualizador de PDF agora? [S/N] "
if errorlevel 2 goto :fim
echo.
echo  Abrindo o Visualizador de PDF...
start "" "%~dp0INICIAR.bat"
goto :fim


rem ============================================================
rem  Mensagens de erro
rem ============================================================

:sem_main
echo.
echo  [ERRO] O arquivo main.py nao foi encontrado nesta pasta.
echo.
echo  Este instalador precisa ficar na pasta principal do projeto,
echo  junto do main.py, do requirements.txt e do INICIAR.bat.
echo.
goto :pausa_erro

:sem_requirements
echo.
echo  [ERRO] O arquivo requirements.txt nao foi encontrado.
echo.
echo  Ele lista as bibliotecas que o programa precisa. Sem ele a
echo  instalacao nao pode continuar.
echo.
echo  Baixe o projeto de novo (o arquivo .zip) e extraia tudo
echo  junto, na mesma pasta.
echo.
goto :pausa_erro

:sem_python
echo.
echo  [ERRO] O Python nao foi encontrado neste computador.
echo.
echo  O Visualizador de PDF precisa do Python 3.10 ou superior
echo  para funcionar.
echo.
echo  Como resolver:
echo    1. Acesse https://www.python.org/downloads/
echo    2. Baixe o instalador do Windows
echo    3. IMPORTANTE: na primeira tela do instalador, marque a
echo       opcao "Add python.exe to PATH"
echo    4. Depois de instalar, FECHE esta janela e abra o
echo       INSTALAR-DEPENDENCIAS.bat de novo
echo.
goto :pausa_erro

:python_antigo
echo.
echo  [ERRO] A versao do Python encontrada e antiga demais.
echo.
echo  O Visualizador de PDF precisa do Python 3.10 ou superior.
echo.
echo  Acesse https://www.python.org/downloads/, instale a versao
echo  atual e rode este instalador de novo.
echo.
goto :pausa_erro

:falha_venv
echo.
echo  [ERRO] Nao foi possivel criar a pasta .venv.
echo.
echo  Causas comuns:
echo    - Sem espaco em disco
echo    - A pasta do projeto esta dentro de uma pasta protegida
echo      (como "Arquivos de Programas"); mova para a Area de
echo      Trabalho ou para Documentos
echo    - Antivirus bloqueando a criacao de arquivos
echo.
echo  Se a pasta .venv ja existir e estiver incompleta, apague-a
echo  e rode este instalador de novo.
echo.
goto :pausa_erro

:falha_venv_ocupada
echo.
echo  [ERRO] Nao foi possivel apagar a pasta .venv antiga.
echo.
echo  Ela existe, mas esta incompleta (provavelmente de uma
echo  tentativa anterior que foi interrompida).
echo.
echo  Como resolver: feche esta janela, abra a pasta do projeto
echo  no Explorador e apague a pasta .venv manualmente. Depois
echo  rode este instalador de novo.
echo.
echo  Se ela nao apagar, algum programa pode estar usando esses
echo  arquivos: feche outros programas e tente outra vez.
echo.
goto :pausa_erro

:falha_pip
echo.
echo  [ERRO] Nao foi possivel baixar ou instalar as bibliotecas.
echo.
echo  Causas comuns:
echo    - Sem conexao com a internet
echo    - Internet instavel ou muito lenta (tente de novo)
echo    - Firewall, antivirus ou rede da escola bloqueando o
echo      acesso ao site pypi.org
echo.
echo  O texto acima mostra o motivo exato informado pelo pip.
echo.
goto :pausa_erro

:falha_verificacao
echo.
echo  [ERRO] A instalacao terminou, mas as bibliotecas nao foram
echo  encontradas pelo programa.
echo.
echo  Tente rodar este instalador de novo. Se o erro continuar,
echo  apague a pasta .venv e rode outra vez.
echo.
goto :pausa_erro

:pausa_erro
echo  Pressione qualquer tecla para fechar esta janela...
pause >nul
endlocal
exit /b 1

:fim
echo.
echo  Pressione qualquer tecla para fechar esta janela...
pause >nul
endlocal
exit /b 0
