# Cria (ou recria) a tarefa que atualiza as cotacoes todo dia as 21:17.
# Se o PC estiver desligado no horario, ela roda assim que possivel.
$raiz = Split-Path -Parent $PSScriptRoot
$acao = New-ScheduledTaskAction -Execute "$raiz\venv\Scripts\pythonw.exe" `
    -Argument "`"$raiz\scripts\rodar_diario.py`"" -WorkingDirectory $raiz
$gatilho = New-ScheduledTaskTrigger -Daily -At '21:17'
$opcoes = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 40)
$usuario = New-ScheduledTaskPrincipal -LogonType Interactive -RunLevel Limited `
    -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name)
Register-ScheduledTask -TaskName 'Monitor de Cotacoes' -Action $acao -Trigger $gatilho `
    -Settings $opcoes -Principal $usuario -Force -ErrorAction Stop `
    -Description 'Atualiza as cotacoes no BigQuery e roda o dbt.'
