[← README](../README.md)

# Alternative: daily `run` with the Windows Task Scheduler

If you prefer not to keep the [bot](telegram-bot.md) running, this schedules the one-shot `jobhunt run`.

`scripts\run_daily.ps1` activates `.venv`, reads the Telegram variables from your user
environment, runs `jobhunt run --notify telegram --prepare` (plus a dated shortlist in
`output\shortlist_<date>.md`) and writes a log to `logs\run_<date>.log` (kept 30 days).

First, check it by hand from the repository folder:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_daily.ps1
Get-Content (Get-ChildItem .\logs\run_*.log | Sort-Object LastWriteTime | Select-Object -Last 1)
```

Then schedule it (Spanish Windows labels in parentheses):

1. Open **Task Scheduler** (*Programador de tareas*): Start → type `taskschd.msc`.
2. **Action → Create Task…** (*Acción → Crear tarea…*; not the "basic task" wizard, which
   hides the setting in step 6).
3. **General** tab (*General*): name `job-hunt-copilot daily`; select **Run only when user is
   logged on** (*Ejecutar solo cuando el usuario haya iniciado sesión*), so the task sees your
   user environment variables and files.
4. **Triggers** tab (*Desencadenadores*) → **New…** (*Nueva…*): **Daily** (*Diariamente*), e.g.
   at 08:30, recur every 1 day → OK.
5. **Actions** tab (*Acciones*) → **New…** (*Nueva…*): **Start a program** (*Iniciar un
   programa*)
   - Program/script (*Programa o script*): `powershell.exe`
   - Add arguments (*Agregar argumentos*):
     `-NoProfile -ExecutionPolicy Bypass -File "C:\path\to\job-hunt-copilot\scripts\run_daily.ps1"`
   - Start in (*Iniciar en*): `C:\path\to\job-hunt-copilot`
6. **Settings** tab (*Configuración*): tick **"Run task as soon as possible after a scheduled
   start is missed"** (*"Ejecutar la tarea lo antes posible si se pasó una hora de inicio
   programada"*), so a day when the PC was off or asleep at 08:30 runs as soon as you log in.
   Optionally tick "If the task fails, restart every 10 minutes, up to 3 times".
7. **Conditions** tab (*Condiciones*): on a laptop, untick "Start the task only if the computer
   is on AC power" if you want it to run on battery.
8. OK, then right-click the task → **Run** (*Ejecutar*) to test it, and check **Last Run Result**
   (*Resultado de la última ejecución*: `0x0` = success) and the newest file in `logs\`.

Equivalent PowerShell (run once, as your user):

```powershell
$repo = "C:\path\to\job-hunt-copilot"
$action = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory $repo `
  -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$repo\scripts\run_daily.ps1`""
$trigger = New-ScheduledTaskTrigger -Daily -At 8:30
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable   # = "run as soon as possible after a missed start"
Register-ScheduledTask -TaskName "job-hunt-copilot daily" -Action $action -Trigger $trigger -Settings $settings
```
