@echo off
rem Copia o histórico do MLflow deste PC (treinos, notas e modelos registrados) para o arquivo
rem applications\deploy\mlflow_dados.tgz, para levar ao servidor na nuvem. Não vai para o Git.
rem Rode com a demo DESLIGADA (PARAR_DEMO.bat) para a cópia sair consistente.
setlocal
cd /d "%~dp0"
echo Copiando o volume do MLflow...
docker run --rm -v g17-central_mlflow_dados:/dados -v "%cd%:/saida" alpine tar czf /saida/mlflow_dados.tgz -C /dados .
if errorlevel 1 (
  echo Falhou. O Docker Desktop esta aberto? A demo ja rodou neste PC alguma vez?
  pause
  exit /b 1
)
echo.
echo Pronto: %cd%\mlflow_dados.tgz
echo Copie para o servidor com (troque o IP):
echo   scp "%cd%\mlflow_dados.tgz" root@IP-DO-SERVIDOR:/root/mlflow_dados.tgz
pause
