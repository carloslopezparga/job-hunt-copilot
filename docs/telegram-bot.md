[← README](../README.md)

# Telegram bot (the main interface)

`jobhunt bot` turns your own Telegram bot into the control panel of the copilot. It runs on
your PC, long-polls Telegram, answers **only your chat** (messages and button presses from
any other chat are ignored without a reply) and **searches by itself once a day**, so it does
not need the Windows Task Scheduler.

| Command | What it does |
| --- | --- |
| `/hoy` | New offers (first seen today or yesterday) that pass your filters, **one message per offer** |
| `/madrid` | Best offers located in Madrid (your `preferred` city) |
| `/espana` | Best offers anywhere in Spain, including remote-from-Spain ones |
| `/pendientes` | Applications with no answer yet, and follow-ups that are due (7 days after applying) |
| `/stats` | Tracker size, pipeline counts, offers passing the filters, last search, daily time |
| `/buscar` | Runs discover + score right now and reports the new matches |
| `/ayuda` | The list of commands |

"Pass your filters" means: score ≥ `scoring.min_score_to_prepare`, location accepted by
`preferences.locations.run_filter`, and not already discarded/applied. At most 10 offers are sent
per command (`--max-offers`). Under every offer there are four buttons:

| Button | What it does |
| --- | --- |
| **Abrir** | Opens the official posting |
| **Preparar** | Generates and sends you the tailored **CV (PDF)** and **cover letter** to review. If `profile.yaml` still has `TODO` fields it says so and generates **nothing** |
| **Descartar** | Marks the offer `discarded`; it disappears from all lists |
| **Aplicada** | Marks it `applied` and schedules the 7-day follow-up. **Only the status changes** |

The bot never applies, never emails employers and never touches LinkedIn: you apply yourself on
the company's site and then press *Aplicada*.

**Daily search.** Every day at `--daily-at HH:MM` (default `09:00`, env `JOBHUNT_BOT_DAILY_AT`,
`--no-daily` to turn it off) the bot runs discover + score and sends a summary plus the new
matches. If the PC was off at that time, it runs as soon as the bot starts. The first full
scoring of a large database takes a few minutes; the bot keeps answering meanwhile.

## Set it up

1. **Create the bot.** In Telegram open a chat with **@BotFather** (check the blue tick), send
   `/newbot`, choose a display name and a username ending in `bot`. BotFather replies with a
   **token** like `123456789:AA...`. Treat it like a password.
2. **Get your chat id.** Open a chat with your new bot and send it any message (e.g. `hola`).
   Then open `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser (replace `<TOKEN>`)
   and look for `"chat":{"id":123456789,...}`. That number is your **chat id**. (If the page
   shows `"result":[]`, send another message to the bot and reload.)
3. **Store both as environment variables** — never in the repository or in `profile.yaml`.
   On Windows, **one command** in PowerShell (current user; it takes effect in new windows,
   and `start_bot.ps1` reads it from your user settings anyway):
   ```powershell
   setx TELEGRAM_BOT_TOKEN "123456789:AA..."; setx TELEGRAM_CHAT_ID "123456789"
   ```
   (or *Start → "Edit environment variables for your account"* /
   *"Editar las variables de entorno de esta cuenta"* → **New…** for each variable).
   macOS/Linux: `export TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=...` in your shell profile.
4. **Run it.** From the repository folder:
   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_bot.ps1
   ```
   (or `jobhunt bot` inside the activated virtual environment). You get a "job-hunt-copilot
   activo" message in Telegram; try `/ayuda`. Options: `-DailyAt 08:30`, `-NoDaily`.
   `start_bot.ps1` activates `.venv`, reads the variables, allows only one running copy,
   restarts the bot if it crashes (and gives up if it cannot even start), and logs to
   `logs\bot_<date>.log` (kept 30 days).

## Start it automatically when you turn on the PC

Register a task that runs `start_bot.ps1` hidden every time you log in (run once, in
PowerShell, as your user; adjust the path):

```powershell
$repo = "C:\path\to\job-hunt-copilot"
$action = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory $repo `
  -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$repo\scripts\start_bot.ps1`""
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
  -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero)   # zero = never stopped after 72 h
Register-ScheduledTask -TaskName "job-hunt-copilot bot" -Action $action -Trigger $trigger -Settings $settings
```

Start it now without rebooting: `Start-ScheduledTask "job-hunt-copilot bot"`. To stop it:
`Stop-ScheduledTask "job-hunt-copilot bot"` (and `Unregister-ScheduledTask "job-hunt-copilot bot"`
to remove it). Without administrator rights you can instead press `Win+R`, type `shell:startup`
and put there a shortcut to `powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy
Bypass -File "C:\path\to\job-hunt-copilot\scripts\start_bot.ps1"`.

The bot lives while you are logged in on that PC: if the PC is off, messages you send are
answered when it starts again (Telegram keeps them for up to 24 h).

Privacy note: *Preparar* uploads your CV and letter (personal data) to Telegram's servers, to
your private chat with your own bot.

## One-off notifications without the bot

`jobhunt run --notify telegram [--prepare]` (same two environment variables) still sends the
new matches of one `run` as plain messages, optionally with the CV and the letter attached.
