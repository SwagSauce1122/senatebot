Original Author: Cheeez99

Maintainer: SwagSauce1122

# SenateBot

SenateBot is a Python Discord bot for managing independent voting bodies (senates). Senators can propose nuts and vote Yea, Neigh, or Abstain. Each senate has its own membership role, posting channel, and nut numbering. Voting closes automatically after 12 hours without a new or changed vote.

## 1. Requirements

- Python 3.13
- Linux distribution with SystemD init system.
- discordpy
- sqlite3
- python-dotenv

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

1. Fill out a separate config.json file as in the example file (PUT IT OUTSIDE OF THE REPO!!!)
2. Fill out your *.env file with your token (PUT IT OUTSIDE OF THE REPO!!!)
3. Run the 'deploy.py' installer script like this: ./deploy --install /path/to/your/config.json
4. Let the script install and answer Y/N to the questions that are asked to you in the script.
5. Check if senatebot started (as root): systemctl status senatebot
6. Test the bot by issuing a command to it such as '/ping' and it will reply with a 'Pong!'

## 4. Configure your server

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

## 5. Command reference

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

## 6. Voting and automatic closing

- A senator submits a nut using `/bill create`. The bot posts it in the configured channel and mentions the senator role.
- Eligible senators select Yea, Neigh, or Abstain using the buttons on the nut.
- Each senator has one vote per nut and may change it while voting remains open.
- The message displays vote totals and voter mentions. Very long voter lists are shortened for Discord embed limits; the underlying votes remain in the database.
- The 12-hour inactivity timer starts when the nut is created. Every new or changed vote resets it. Selecting the same vote again does not reset it.
- The nut displays its deadline. A background task closes expired nuts and disables their voting buttons. The visible update may lag slightly behind the deadline.
- Closed nuts cannot accept further votes. The bot records results; it does not automatically enact legislation or determine a passing threshold.
- Changing a senate's role changes eligibility for existing open nuts; previous votes are retained. Changing its channel affects future nuts, not existing messages.
- Nut numbers are local to each senate. Always select the correct senate when closing or refreshing a nut.


Extra notes:
- Restoring a database does not restore deleted Discord messages or reverse changes already made in Discord. Use `/bill refresh` for existing messages that need to be synchronized with the restored database. Avoid restoring old backups unless necessary.

- Voting data and deadlines persist across normal restarts. Expired nuts are processed after the bot reconnects. While the bot is offline, users cannot submit votes through it.

