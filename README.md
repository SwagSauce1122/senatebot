Original Author: Cheeez99

Maintainer: SwagSauce1122

# SenateBot

SenateBot is a Python Discord bot for managing independent voting bodies (senates). Senators can propose nuts and vote Yea, Neigh, or Abstain. Each senate has its own membership role, posting channel, and nut numbering. Voting closes automatically after 12 hours without a new or changed vote.

## 1. Requirements

- A Discord account with permission to manage the destination server.
- Python 3.13 (the version used during development): https://www.python.org/downloads/
- An internet-connected computer or hosting service that can run Python continuously.
- The SenateBot source files.

On Windows, enable **Add Python to PATH** when installing Python if offered.

## 2. Create your own Discord bot

1. Open https://discord.com/developers/applications and sign in.
2. Select **New Application**, name it SenateBot (or any name you prefer), and create it.
3. Open the **Bot** tab. Under Token, select **Reset Token** to generate your bot token. Complete any verification requested by Discord.
4. Keep the token private. It is effectively the bot's password. Do not send it to anyone, post it in Discord, or upload it to GitHub.
5. Leave the privileged gateway intents disabled. SenateBot does not require them.
6. Open **Installation**. Enable **Guild Install** (server installation); User Install is not needed.
7. Use the Discord-provided install link and configure the Guild Install scopes:
   - `bot`
   - `applications.commands`
8. Configure these bot permissions:
   - View Channels
   - Send Messages
   - Embed Links
   - Read Message History
9. Save your settings, open the installation link, choose your server, and authorize the bot. You must have sufficient server permissions to install it.

Administrator permission is not required. Discord's portal labels may change; the important settings are the server installation scopes and permissions listed above.

## 3. Install the source code

Extract the ZIP into a permanent folder, such as `C:\SenateBot`. The folder should contain:

```text
SenateBot/
    main.py
    database.py
    voting.py
    requirements.txt
    .gitignore
    .env.example
    README.md
```

Open PowerShell in that folder (in File Explorer, type `powershell` into the address bar and press Enter).

Verify Python is installed:

```powershell
py --version
```

Install dependencies:

```powershell
py -m pip install -r requirements.txt
```

Create the private configuration file:

```powershell
Copy-Item .env.example .env
notepad .env
```

Replace the placeholder with the token from your own Discord application:

```dotenv
DISCORD_TOKEN=YOUR_BOT_TOKEN_HERE
```

Save and close Notepad. Make sure the filename is exactly `.env`, not `.env.txt`. Never include this file in a shared ZIP.

## 4. Start SenateBot

From the project folder, run:

```powershell
py main.py
```

The terminal should report that the bot logged in, synchronized slash commands, and is online. A fresh `senate.db` database will be created automatically. Leave the terminal open while the bot is running.

In Discord, enter `/ping`. The bot should respond `Pong!`. If commands do not appear immediately, wait briefly and reload Discord.

To stop the bot, press Ctrl+C in the terminal.

On Linux or macOS, use `python3 -m pip install -r requirements.txt`, `cp .env.example .env`, edit `.env` with your preferred editor, and run `python3 main.py`. A virtual environment is recommended where the operating system requires one.

## 5. Configure your server

### Moderator role

As a server administrator, run `/senate setmodrole` and select your existing moderator role. Administrators retain management access automatically. Moderators do not gain voting rights unless they also have the relevant senator role.

### Senator roles and channels

For each independent senate:

1. Create or select a Discord role for its senators.
2. Assign that role to the appropriate members.
3. Create or select a text channel for its nuts.
4. Ensure SenateBot can view the channel, send messages, embed links, and read message history. Channel-specific overrides can block server-wide permissions.
5. Make the senator role mentionable if you want nut creation to notify its members. Alternatively, grant the bot the relevant mention permission only where needed. Members' notification settings may still suppress notifications.
6. Run `/senate create` and supply the senate name, senator role, and nut channel.

Example: create a General Senate with the General Senator role and #general-nuts channel. Create a separate Executive Senate with its own role and channel. Each senate has independent nut numbering and votes.

## 6. Command reference

Discord presents command arguments as selectable fields. Select the senate from autocomplete when available.

| Command | Arguments | Who can use it | Purpose |
|---|---|---|---|
| `/ping` | None | Anyone with command access | Test the bot. |
| `/senate setmodrole` | role | Administrators | Configure the management role. |
| `/senate create` | name, role, channel | Administrators/moderators | Register a senate. |
| `/senate list` | None | Server members | List registered senates. |
| `/senate rename` | senate_id, new_name | Administrators/moderators | Rename a senate and update its nut messages. |
| `/senate edit` | senate_id, role (optional), channel (optional) | Administrators/moderators | Change the role or future nut channel. Supply at least one change. |
| `/senate delete` | senate_id, confirm | Administrators/moderators | Delete a senate. If it contains nuts, requires 3 additional confirmation layers (2 buttons + typing the senate name) and deletes its nuts and votes. |
| `/bill create` | senate_id, title, description | Members of the selected senate | Propose and publish a nut. |
| `/bill list` | senate_id, status (optional) | Senators of that senate or administrators/moderators | List all, open, or closed nuts, with message links. |
| `/bill close` | senate_id, bill_number | Administrators/moderators or the nut author who remains a senator | End voting manually. |
| `/bill refresh` | senate_id, bill_number | Administrators/moderators | Repair an existing nut message and its buttons. |

Senate names must be 1–100 characters. Nut titles must be 1–256 characters; descriptions must be 1–2500 characters. The `@everyone` role cannot be used as a senator or moderator role.

## 7. Voting and automatic closing

- A senator submits a nut using `/bill create`. The bot posts it in the configured channel and mentions the senator role.
- Eligible senators select Yea, Neigh, or Abstain using the buttons on the nut.
- Each senator has one vote per nut and may change it while voting remains open.
- The message displays vote totals and voter mentions. Very long voter lists are shortened for Discord embed limits; the underlying votes remain in the database.
- The 12-hour inactivity timer starts when the nut is created. Every new or changed vote resets it. Selecting the same vote again does not reset it.
- The nut displays its deadline. A background task closes expired nuts and disables their voting buttons. The visible update may lag slightly behind the deadline.
- Closed nuts cannot accept further votes. The bot records results; it does not automatically enact legislation or determine a passing threshold.
- Changing a senate's role changes eligibility for existing open nuts; previous votes are retained. Changing its channel affects future nuts, not existing messages.
- Nut numbers are local to each senate. Always select the correct senate when closing or refreshing a nut.

## 8. Hosting continuously

The bot is online only while its Python process is running and connected to Discord. Creating a Discord application does not provide hosting.

### Option A: Your own computer

Keep the computer powered on, connected to the internet, and prevent automatic sleep. Run `py main.py` from the project folder. Restart the bot after a reboot or use a startup task if desired.

### Option B: A hosting service or VPS

Choose a service that supports long-running Python processes, environment variables, persistent writable storage, and automatic restarts. Hosting costs and availability depend on the provider.

- Upload the source files, not your private token or test database.
- Install dependencies from `requirements.txt`.
- Set the `DISCORD_TOKEN` environment variable using the provider's secret settings.
- Start with `python main.py` (or `python3 main.py`, depending on the environment).
- Configure the working directory and persistent storage so `senate.db` remains in the same writable location across restarts and deployments. The supplied code uses a relative database filename; merely attaching a volume elsewhere does not protect the database. If the provider cannot persist the working directory, adapt `DATABASE_NAME` in `database.py` to point to the mounted persistent directory.
- Enable automatic process restarts and run only one instance of the bot against the database.

Do not use a service that suspends the process when idle if continuous voting availability is required. Provider-specific deployment steps are not included because they vary by host.

## 9. Backups and maintenance

`senate.db` contains senate settings, bills, votes, and Discord message references. Do not delete it unless you intend to lose that data.

For a simple Windows backup, stop the bot with Ctrl+C and run:

```powershell
Copy-Item senate.db senate_backup.db
```

Store backups securely and preferably outside the project folder. For a restore, stop the bot first and run:

```powershell
Copy-Item senate_backup.db senate.db -Force
```

Then restart the bot. Restoring a database does not restore deleted Discord messages or reverse changes already made in Discord. Use `/bill refresh` for existing messages that need to be synchronized with the restored database. Avoid restoring old backups unless necessary.

Voting data and deadlines persist across normal restarts. Expired nuts are processed after the bot reconnects. While the bot is offline, users cannot submit votes through it.

## 10. Troubleshooting

| Problem | What to check |
|---|---|
| Bot is offline | Check the terminal, internet connection, token, and whether the Python process is running. |
| Python or `py` is not recognized | Install Python and reopen the terminal. On some systems use `python` or `python3`. |
| ModuleNotFoundError | Install dependencies using the same Python interpreter used to run the bot. |
| Token not found | Check that `.env` is correctly named and contains `DISCORD_TOKEN`. |
| Invalid token | Reset the token in your Developer Portal, update the secret, and restart. |
| Slash commands missing | Verify `applications.commands` scope, successful command synchronization, and channel command permissions; reload Discord. |
| Cannot create a nut | Check that the user has the selected senate's role and the bot has permissions in its channel. |
| Senators are not notified | Check role mentionability, bot permissions, and members' notification settings. |
| Nut posted but command reports an error | Check `/bill list` or the destination channel before retrying to avoid duplicate nuts. Inspect the terminal for interaction errors. |
| Voting buttons or totals look incorrect | Use `/bill refresh` as a moderator and check the terminal. |
| Nut message was deleted | Refresh cannot recreate a deleted message. The database record remains. |
| Database disappears after deployment | Verify the working directory and persistent storage configuration. Restore a backup if available. |

If a token is accidentally exposed, reset it immediately in the Developer Portal, update the private configuration, and restart the bot.

## 11. First-run acceptance checklist

- [ ] `/ping` works.
- [ ] Moderator role is configured.
- [ ] Two test senates have separate roles and channels.
- [ ] Senators can create nuts and receive a success confirmation.
- [ ] Nut numbering is independent for each senate.
- [ ] Yea, Neigh, and Abstain work; changing a vote updates the totals.
- [ ] Unauthorized users cannot vote or manage senates.
- [ ] New or changed votes reset the deadline; identical votes do not.
- [ ] Manual closing disables voting.
- [ ] `/bill refresh` works on open and closed nuts.
- [ ] Restarting preserves the database and voting buttons.
- [ ] Automatic closing works after 12 hours of inactivity.
- [ ] Persistent storage and backups are configured before production use.

## 12. Ownership and security

This source distribution is intended to be run using the recipient's own Discord application, token, server configuration, and hosting account. The original developer's application and test database are not required. Never share the production token or database publicly. The server owner is responsible for hosting, backups, access management, and future maintenance.

SenateBot is not affiliated with Discord.
