# MIT License
#
# Copyright (c) 2026 Cheeez99
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.


import discord
from discord.ext import commands, tasks
from dotenv import load_dotenv
import os
import time
from discord import app_commands
from database import (
    initialize_database,
    create_senate,
    get_senates,
    get_senate,
    create_bill,
    set_bill_message,
    get_bill,
    close_bill,
    get_bills,
    rename_senate,
    edit_senate,
    set_moderator_role,
    get_moderator_role,
    get_bill_number,
    get_bill_id,
    get_expired_bills,
    get_bill_deadline,
    get_senate_bill_counts,
    delete_senate,
    delete_senate_with_bills,
    delete_unpublished_bill
)
from voting import VotingView, build_bill_embed, vote_lock

# Load and validate the Discord bot token
COMMIT = '__VERSION__'
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

if not TOKEN:
    raise RuntimeError("Discord token not found in .env file.")

# Initialize the Discord bot
intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

# Group all senate management commands together
senate_group = app_commands.Group(
    name="senate",
    description="Manage the server's senates."
)

bot.tree.add_command(senate_group)

# Group all bill management commands together
bill_group = app_commands.Group(
    name="bill",
    description="Create and manage senate nuts."
)

bot.tree.add_command(bill_group)

# Automatically close bills after their inactivity deadline
@tasks.loop(seconds=15)
async def check_expired_bills():

    async with vote_lock:

        # Retrieve all open bills that have expired
        expired_bills = get_expired_bills()

        for bill_id in expired_bills:

            bill = get_bill(bill_id)

            if bill is None:
                continue

            (
                bill_id, senate_id, author_id, title,
                description, message_id, status, guild_id,
                senate_name, role_id, channel_id
            ) = bill

            # Verify that the bill is still open and expired
            deadline = get_bill_deadline(bill_id)

            if status != "open":
                continue

            if deadline is None or time.time() < deadline:
                continue

            # Close the bill in the database
            if not close_bill(bill_id):
                continue

            # Retrieve the original Discord message
            try:
                channel = bot.get_channel(channel_id)

                if channel is None:
                    channel = await bot.fetch_channel(channel_id)

                message = await channel.fetch_message(message_id)

                # Disable all voting buttons
                view = VotingView()

                for button in view.children:
                    button.disabled = True

                # Update the message with the final voting results
                await message.edit(
                    embed=build_bill_embed(bill_id),
                    view=view
                )

                print(
                    f"Automatically closed {senate_name} "
                    f"Bill #{get_bill_number(bill_id)}."
                )

            except discord.HTTPException as error:
                print(
                    f"Unable to update closed bill "
                    f"{bill_id}: {error}"
                )


# Wait until Discord is connected before checking bills
@check_expired_bills.before_loop
async def before_check_expired_bills():
    await bot.wait_until_ready()

# Register persistent buttons and start background tasks
@bot.event
async def setup_hook():
    bot.add_view(VotingView())
    check_expired_bills.start()

# Runs when the bot successfully connects to Discord
@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")

    # Register slash commands with Discord
    synced = await bot.tree.sync()
    print(f"Synced {len(synced)} slash commands.")

    print("SenateBot is online!")

# Determine whether a user has senate management permissions
def is_moderator(interaction: discord.Interaction):

    # Reject interactions outside a server
    if interaction.guild is None:
        return False

    # Administrators automatically have moderator access
    if interaction.user.guild_permissions.administrator:
        return True

    # Retrieve the server's configured moderator role
    moderator_role_id = get_moderator_role(
        interaction.guild_id
    )

    if moderator_role_id is None:
        return False

    # Check whether the user has the moderator role
    return moderator_role_id in [
        role.id for role in interaction.user.roles
    ]

# Allow administrators to configure the moderator role
@senate_group.command(
    name="setmodrole",
    description="Configure the role that manages senates."
)
@app_commands.guild_only()
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(
    role="The role authorized to manage senates."
)
async def senate_setmodrole(
    interaction: discord.Interaction,
    role: discord.Role
):
    # Prevent everyone from receiving management permissions
    if role.is_default():
        await interaction.response.send_message(
            "You cannot use the @everyone role.",
            ephemeral=True
        )
        return

    # Save the moderator role in the database
    set_moderator_role(
        interaction.guild_id,
        role.id
    )

    # Confirm the updated moderator role
    await interaction.response.send_message(
        f"Senate moderator role set to {role.mention}.",
        ephemeral=True,
        allowed_mentions=discord.AllowedMentions.none()
    )

# Allow administrators to register a new senate
@senate_group.command(
    name="create",
    description="Create a new senate."
)
@app_commands.guild_only()
@app_commands.check(is_moderator)
@app_commands.describe(
    name="The name of the senate.",
    role="The role assigned to senators.",
    channel="The channel where nuts will be posted."
)
async def senate_create(
    interaction: discord.Interaction,
    name: str,
    role: discord.Role,
    channel: discord.TextChannel
):
    # Validate the senate name and role
    name = name.strip()

    if not name or len(name) > 100:
        await interaction.response.send_message(
            "Senate names must contain 1-100 characters.",
            ephemeral=True
        )
        return

    if role.is_default():
        await interaction.response.send_message(
            "You cannot use the @everyone role.",
            ephemeral=True
        )
        return

    # Attempt to register the senate in the database
    success = create_senate(
        interaction.guild_id,
        name,
        role.id,
        channel.id
    )

    if not success:
        await interaction.response.send_message(
            "A senate with that name already exists.",
            ephemeral=True
        )
        return

    # Display the newly created senate
    embed = discord.Embed(
        title="Senate Created",
        color=discord.Color.green()
    )

    embed.add_field(name="Name", value=name, inline=False)
    embed.add_field(name="Role", value=role.mention)
    embed.add_field(name="Channel", value=channel.mention)

    await interaction.response.send_message(embed=embed)

# Display all registered senates in the current server
@senate_group.command(
    name="list",
    description="Display all registered senates."
)
@app_commands.guild_only()
async def senate_list(interaction: discord.Interaction):

    senates = get_senates(interaction.guild_id)

    if not senates:
        await interaction.response.send_message(
            "No senates have been created yet.",
            ephemeral=True
        )
        return

    # Display each senate, with up to 25 fields per embed
    embeds = []

    for start in range(0, len(senates), 25):
        embed = discord.Embed(
            title="Registered Senates",
            color=discord.Color.blue()
        )

        for senate_id, name, role_id, channel_id in senates[start:start + 25]:
            embed.add_field(
                name=f"{name} (ID: {senate_id})",
                value=f"Role: <@&{role_id}>\nChannel: <#{channel_id}>",
                inline=False
            )

        embeds.append(embed)

    await interaction.response.send_message(embed=embeds[0])

    for embed in embeds[1:]:
        await interaction.followup.send(embed=embed)

# Allow administrators to rename an existing senate
@senate_group.command(
    name="rename",
    description="Rename an existing senate."
)
@app_commands.guild_only()
@app_commands.check(is_moderator)
@app_commands.describe(
    senate_id="Select the senate to rename.",
    new_name="The new name of the senate."
)
async def senate_rename(
    interaction: discord.Interaction,
    senate_id: int,
    new_name: str
):
    # Validate the senate and its new name
    senate = get_senate(interaction.guild_id, senate_id)
    new_name = new_name.strip()

    if senate is None:
        await interaction.response.send_message(
            "That senate does not exist.",
            ephemeral=True
        )
        return

    if not new_name or len(new_name) > 100:
        await interaction.response.send_message(
            "Senate names must contain 1-100 characters.",
            ephemeral=True
        )
        return

    old_name = senate[1]

    # Defer the response because updating messages may take time
    await interaction.response.defer(ephemeral=True)

    async with vote_lock:

        # Update the senate's name
        success = rename_senate(
            interaction.guild_id,
            senate_id,
            new_name
        )

        if not success:
            await interaction.followup.send(
                "Unable to rename the senate. That name may already exist."
            )
            return

        # Retrieve existing bills
        bills = get_bills(senate_id)

        updated = 0
        failed = 0

        # Update each bill in its original channel
        for bill_id, title, status, message_id, channel_id in bills:

            channel = interaction.guild.get_channel(channel_id)

            if channel is None:
                failed += 1
                continue

            try:
                message = await channel.fetch_message(message_id)

                await message.edit(
                    embed=build_bill_embed(bill_id)
                )

                updated += 1

            except discord.HTTPException:
                failed += 1

    # Display the results of the rename
    await interaction.followup.send(
        f"**{old_name}** has been renamed to **{new_name}**.\n"
        f"Nuts updated: {updated}\n"
        f"Nuts unable to update: {failed}"
    )

# Suggest all senates for administrator commands
async def admin_senate_autocomplete(
    interaction: discord.Interaction,
    current: str
):
    if not is_moderator(interaction):
        return []

    senates = get_senates(interaction.guild_id)
    choices = []

    for senate_id, name, role_id, channel_id in senates:

        if str(current).lower() in name.lower():
            choices.append(
                app_commands.Choice(
                    name=name,
                    value=senate_id
                )
            )

    return choices[:25]


# Attach autocomplete to the rename command
senate_rename.autocomplete("senate_id")(
    admin_senate_autocomplete
)

# Allow administrators to edit an existing senate
@senate_group.command(
    name="edit",
    description="Change a senate's assigned role or channel."
)
@app_commands.guild_only()
@app_commands.check(is_moderator)
@app_commands.describe(
    senate_id="Select the senate to edit.",
    role="The new senator role.",
    channel="The new channel for future nuts."
)
async def senate_edit(
    interaction: discord.Interaction,
    senate_id: int,
    role: discord.Role = None,
    channel: discord.TextChannel = None
):
    # Verify that at least one change was requested
    if role is None and channel is None:
        await interaction.response.send_message(
            "You must select a new role or channel.",
            ephemeral=True
        )
        return

    await interaction.response.defer(ephemeral=True)

    async with vote_lock:

        # Retrieve and validate the senate
        senate = get_senate(interaction.guild_id, senate_id)

        if senate is None:
            await interaction.followup.send(
                "That senate does not exist."
            )
            return

        senate_id, senate_name, role_id, channel_id = senate

        # Validate and update the assigned role
        if role is not None:

            if role.is_default():
                await interaction.followup.send(
                    "You cannot use the @everyone role."
                )
                return

            role_id = role.id

        # Validate and update the assigned channel
        if channel is not None:

            permissions = channel.permissions_for(
                interaction.guild.me
            )

            if not (
                permissions.view_channel
                and permissions.send_messages
                and permissions.embed_links
                and permissions.read_message_history
            ):
                await interaction.followup.send(
                    "I do not have the required permissions "
                    "in that channel."
                )
                return

            channel_id = channel.id

        # Save the updated senate information
        success = edit_senate(
            interaction.guild_id,
            senate_id,
            role_id,
            channel_id
        )

        if not success:
            await interaction.followup.send(
                "Unable to update the senate."
            )
            return

    # Display the updated senate information
    embed = discord.Embed(
        title="Senate Updated",
        color=discord.Color.green()
    )

    embed.add_field(
        name="Name",
        value=senate_name,
        inline=False
    )

    embed.add_field(
        name="Role",
        value=f"<@&{role_id}>"
    )

    embed.add_field(
        name="Channel",
        value=f"<#{channel_id}>"
    )

    await interaction.followup.send(embed=embed)


# Reuse administrator senate autocomplete
senate_edit.autocomplete("senate_id")(
    admin_senate_autocomplete
)

# Final typed confirmation modal (layer 3 of 3) for deleting a senate with bills
class DeleteSenateFinalModal(discord.ui.Modal, title="Final Confirmation (3/3)"):
    confirm_name = discord.ui.TextInput(
        label="Type the exact senate name to confirm",
        required=True,
        max_length=100
    )

    def __init__(self, parent_view: "DeleteSenateConfirmView"):
        super().__init__()
        self.parent_view = parent_view
        self.confirm_name.placeholder = parent_view.senate_name[:100]

    async def on_submit(self, interaction: discord.Interaction):
        if self.parent_view.finished:
            await interaction.response.send_message(
                "This deletion confirmation is no longer active.",
                ephemeral=True
            )
            return

        if not is_moderator(interaction):
            await interaction.response.send_message(
                "You do not have permission to use this command.",
                ephemeral=True
            )
            return

        if self.confirm_name.value.strip() != self.parent_view.senate_name:
            self.parent_view.finished = True
            self.parent_view.disable_all_items()
            if self.parent_view.message is not None:
                try:
                    await self.parent_view.message.edit(
                        embed=discord.Embed(
                            title="Deletion Cancelled",
                            description=(
                                f"Confirmation name did not match "
                                f"**{self.parent_view.senate_name}**."
                            ),
                            color=discord.Color.dark_gray()
                        ),
                        view=self.parent_view
                    )
                except discord.HTTPException:
                    pass

            await interaction.response.send_message(
                f"Confirmation name did not match "
                f"**{self.parent_view.senate_name}**. Deletion cancelled.",
                ephemeral=True,
                allowed_mentions=discord.AllowedMentions.none()
            )
            return

        self.parent_view.finished = True
        self.parent_view.disable_all_items()

        await interaction.response.defer(ephemeral=True)

        async with vote_lock:
            senate = get_senate(
                self.parent_view.guild_id,
                self.parent_view.senate_id
            )

            if senate is None:
                deleted = False
                bills_deleted = 0
                open_bills_deleted = 0
                votes_deleted = 0
                missing = True
            else:
                missing = False
                (
                    deleted,
                    bills_deleted,
                    open_bills_deleted,
                    votes_deleted
                ) = delete_senate_with_bills(
                    self.parent_view.guild_id,
                    self.parent_view.senate_id
                )

        if self.parent_view.message is not None:
            try:
                if deleted:
                    status_embed = discord.Embed(
                        title="Senate Deleted",
                        description=(
                            f"**{self.parent_view.senate_name}** has been "
                            "permanently deleted."
                        ),
                        color=discord.Color.dark_red()
                    )
                else:
                    status_embed = discord.Embed(
                        title="Deletion Aborted",
                        description="That senate no longer exists.",
                        color=discord.Color.dark_gray()
                    )
                await self.parent_view.message.edit(
                    embed=status_embed,
                    view=self.parent_view
                )
            except discord.HTTPException:
                pass

        if missing or not deleted:
            await interaction.followup.send(
                "That senate no longer exists.",
                allowed_mentions=discord.AllowedMentions.none()
            )
            return

        await interaction.followup.send(
            f"**{self.parent_view.senate_name}** has been permanently deleted.\n"
            f"Nuts deleted: {bills_deleted} ({open_bills_deleted} active)\n"
            f"Votes deleted: {votes_deleted}",
            allowed_mentions=discord.AllowedMentions.none()
        )


# Two-button confirmation view (layers 1 and 2 of 3) before the final modal
class DeleteSenateConfirmView(discord.ui.View):
    def __init__(
        self,
        guild_id: int,
        senate_id: int,
        senate_name: str,
        invoker_id: int,
        total_bills: int,
        open_bills: int,
        total_votes: int
    ):
        super().__init__(timeout=60)
        self.guild_id = guild_id
        self.senate_id = senate_id
        self.senate_name = senate_name
        self.invoker_id = invoker_id
        self.total_bills = total_bills
        self.open_bills = open_bills
        self.total_votes = total_votes
        self.stage = 1
        self.finished = False
        self.message = None

    def disable_all_items(self):
        for child in self.children:
            child.disabled = True

    def build_stage_embed(self):
        if self.stage == 1:
            return discord.Embed(
                title="Confirm Senate Deletion (1/3)",
                description=(
                    f"**{self.senate_name}** contains **{self.total_bills}** "
                    f"nut(s) (**{self.open_bills}** active) and "
                    f"**{self.total_votes}** vote(s).\n\n"
                    "Deleting it will permanently remove this senate, all of "
                    "its nuts, and all associated votes from the database."
                ),
                color=discord.Color.orange()
            )

        return discord.Embed(
            title="Are You Really Sure? (2/3)",
            description=(
                f"This action **cannot be undone**. You are about to "
                f"permanently delete **{self.senate_name}** along with "
                f"**{self.total_bills}** nut(s) (**{self.open_bills}** active) "
                f"and **{self.total_votes}** vote(s).\n\n"
                "Click **Yes, I Understand (2/3)** to proceed to the final "
                "typed confirmation."
            ),
            color=discord.Color.red()
        )

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.invoker_id:
            await interaction.response.send_message(
                "Only the moderator who started this command can confirm it.",
                ephemeral=True
            )
            return False

        if not is_moderator(interaction):
            self.finished = True
            self.disable_all_items()
            await interaction.response.edit_message(
                embed=discord.Embed(
                    title="Deletion Cancelled",
                    description="You no longer have permission to delete this senate.",
                    color=discord.Color.dark_gray()
                ),
                view=self
            )
            return False

        return True

    async def on_timeout(self):
        if self.finished:
            return

        self.finished = True
        self.disable_all_items()

        if self.message is not None:
            try:
                await self.message.edit(
                    embed=discord.Embed(
                        title="Deletion Confirmation Expired",
                        description=(
                            f"No confirmation was completed in time. "
                            f"**{self.senate_name}** was not deleted."
                        ),
                        color=discord.Color.dark_gray()
                    ),
                    view=self
                )
            except discord.HTTPException:
                pass

    @discord.ui.button(
        label="Continue (1/3)",
        style=discord.ButtonStyle.danger
    )
    async def continue_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):
        if self.finished:
            await interaction.response.send_message(
                "This deletion confirmation is no longer active.",
                ephemeral=True
            )
            return

        if self.stage == 1:
            self.stage = 2
            button.label = "Yes, I Understand (2/3)"
            await interaction.response.edit_message(
                embed=self.build_stage_embed(),
                view=self
            )
            return

        await interaction.response.send_modal(DeleteSenateFinalModal(self))

    @discord.ui.button(
        label="Cancel",
        style=discord.ButtonStyle.secondary
    )
    async def cancel_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):
        self.finished = True
        self.disable_all_items()
        await interaction.response.edit_message(
            embed=discord.Embed(
                title="Deletion Cancelled",
                description=f"**{self.senate_name}** was not deleted.",
                color=discord.Color.dark_gray()
            ),
            view=self
        )


# Allow moderators to delete a senate (3 layers of confirmation if it has bills)
@senate_group.command(
    name="delete",
    description="Delete a senate (extra confirmation required if it has nuts)."
)
@app_commands.guild_only()
@app_commands.check(is_moderator)
@app_commands.describe(
    senate_id="Select the senate to delete.",
    confirm="Confirm that you want to delete this senate."
)
async def senate_delete(
    interaction: discord.Interaction,
    senate_id: int,
    confirm: bool
):
    # Require explicit confirmation before deleting
    if not confirm:
        await interaction.response.send_message(
            "Deletion cancelled.",
            ephemeral=True
        )
        return

    await interaction.response.defer(ephemeral=True)

    async with vote_lock:

        # Retrieve and validate the selected senate
        senate = get_senate(
            interaction.guild_id,
            senate_id
        )

        if senate is None:
            await interaction.followup.send(
                "That senate does not exist."
            )
            return

        senate_name = senate[1]

        # Attempt to delete immediately if the senate has no bills
        success = delete_senate(
            interaction.guild_id,
            senate_id
        )

        if success:
            await interaction.followup.send(
                f"**{senate_name}** has been successfully deleted.",
                allowed_mentions=discord.AllowedMentions.none()
            )
            return

        # Senate has existing bills; require 3 interactive confirmation layers
        total_bills, open_bills, total_votes = get_senate_bill_counts(senate_id)

    view = DeleteSenateConfirmView(
        guild_id=interaction.guild_id,
        senate_id=senate_id,
        senate_name=senate_name,
        invoker_id=interaction.user.id,
        total_bills=total_bills,
        open_bills=open_bills,
        total_votes=total_votes
    )

    message = await interaction.followup.send(
        embed=view.build_stage_embed(),
        view=view,
        allowed_mentions=discord.AllowedMentions.none(),
        wait=True
    )
    view.message = message


# Reuse moderator senate autocomplete
senate_delete.autocomplete("senate_id")(
    admin_senate_autocomplete
)

# Allow senators to submit bills to their senate
@bill_group.command(
    name="create",
    description="Submit a new nut to a senate."
)
@app_commands.guild_only()
@app_commands.describe(
    senate_id="Select the senate to submit the nut to.",
    title="The title of the nut.",
    description="The description of the nut."
)
async def bill_create(
    interaction: discord.Interaction,
    senate_id: int,
    title: str,
    description: str
):
    # Retrieve and validate the selected senate
    senate = get_senate(interaction.guild_id, senate_id)

    if senate is None:
        await interaction.response.send_message(
            "That senate does not exist.",
            ephemeral=True
        )
        return

    senate_id, senate_name, role_id, channel_id = senate

    # Verify that the user belongs to the selected senate
    if role_id not in [role.id for role in interaction.user.roles]:
        await interaction.response.send_message(
            "You are not a member of this senate.",
            ephemeral=True
        )
        return

    # Validate the bill's title and description
    title = title.strip()
    description = description.strip()

    if not title or len(title) > 256:
        await interaction.response.send_message(
            "The title must contain 1-256 characters.",
            ephemeral=True
        )
        return

    # Limit the description to reserve space for voting results
    if not description or len(description) > 2500:
        await interaction.response.send_message(
            "The description must contain 1-2500 characters.",
            ephemeral=True
        )
        return

    # Retrieve the senate's Discord channel and role
    channel = interaction.guild.get_channel(channel_id)
    role = interaction.guild.get_role(role_id)

    if channel is None or role is None:
        await interaction.response.send_message(
            "The senate's channel or role no longer exists.",
            ephemeral=True
        )
        return

    # Verify that the bot can post the bill
    permissions = channel.permissions_for(interaction.guild.me)

    # Verify all permissions required to manage bill messages
    if not (
        permissions.view_channel
        and permissions.send_messages
        and permissions.embed_links
        and permissions.read_message_history
    ):
        await interaction.response.send_message(
            "I do not have permission to post in that channel.",
            ephemeral=True
        )
        return
    
    # Acknowledge the interaction before creating the bill
    await interaction.response.defer(ephemeral=True)

    async with vote_lock:

        # Retrieve the latest senate information
        senate = get_senate(interaction.guild_id, senate_id)

        if senate is None:
            await interaction.followup.send(
                "That senate no longer exists."
            )
            return

        senate_id, senate_name, role_id, channel_id = senate

        # Recheck membership in case the senate role changed
        if role_id not in [role.id for role in interaction.user.roles]:
            await interaction.followup.send(
                "You are not a member of this senate."
            )
            return

        # Retrieve the current channel and role
        channel = interaction.guild.get_channel(channel_id)
        role = interaction.guild.get_role(role_id)

        if channel is None or role is None:
            await interaction.followup.send(
                "The senate's channel or role no longer exists."
            )
            return

        # Recheck the bot's channel permissions
        permissions = channel.permissions_for(interaction.guild.me)

        if not (
            permissions.view_channel
            and permissions.send_messages
            and permissions.embed_links
            and permissions.read_message_history
        ):
            await interaction.followup.send(
                "I do not have the required channel permissions."
            )
            return

        # Save the bill to the database
        bill_id = create_bill(
            senate_id,
            interaction.user.id,
            title,
            description
        )

        # Construct and attempt to publish the bill
        try:
            embed = build_bill_embed(bill_id)

            message = await channel.send(
                content=role.mention,
                embed=embed,
                view=VotingView(),
                allowed_mentions=discord.AllowedMentions(
                    roles=[role],
                    everyone=False,
                    users=False
                )
            )

        except discord.HTTPException as error:

            # Remove the unpublished bill if Discord rejects it
            if error.status in (400, 403, 404):
                delete_unpublished_bill(bill_id)

            print(f"Unable to publish bill {bill_id}: {error}")

            await interaction.followup.send(
                "The nut could not be posted successfully. "
                "Contact a moderator if the problem continues."
            )
            return

        # Link the published message to the database
        set_bill_message(bill_id, message.id)

        # Retrieve the senate-specific bill number
        bill_number = get_bill_number(bill_id)

    # Confirm successful bill creation
    await interaction.followup.send(
        f"Nut #{bill_number} was successfully posted in {channel.mention}!",
        ephemeral=True
    )

# Suggest senates that the user belongs to
@bill_create.autocomplete("senate_id")
async def senate_autocomplete(
    interaction: discord.Interaction,
    current: str
):
    senates = get_senates(interaction.guild_id)
    user_roles = [role.id for role in interaction.user.roles]

    choices = []

    # Filter senates by membership and search input
    for senate_id, name, role_id, channel_id in senates:

        if role_id not in user_roles:
            continue

        if str(current).lower() in name.lower():
            choices.append(
                app_commands.Choice(
                    name=name,
                    value=senate_id
                )
            )

    # Discord allows a maximum of 25 autocomplete choices
    return choices[:25]

# Close a bill using its senate-specific bill number
@bill_group.command(
    name="close",
    description="Close voting on a nut."
)
@app_commands.guild_only()
@app_commands.describe(
    senate_id="Select the senate.",
    bill_number="The nut number within the senate."
)
async def bill_close(
    interaction: discord.Interaction,
    senate_id: int,
    bill_number: int
):
    await interaction.response.defer(ephemeral=True)

    async with vote_lock:

        # Verify that the senate belongs to this server
        senate = get_senate(interaction.guild_id, senate_id)

        if senate is None:
            await interaction.followup.send(
                "That senate does not exist."
            )
            return

        # Convert the displayed bill number to its internal ID
        bill_id = get_bill_id(senate_id, bill_number)

        if bill_id is None:
            await interaction.followup.send(
                "That nut does not exist in this senate."
            )
            return

        # Retrieve the bill using its internal ID
        bill = get_bill(bill_id)

        if bill is None:
            await interaction.followup.send(
                "That nut does not exist."
            )
            return

        (
            bill_id, senate_id, author_id, title,
            description, message_id, status, guild_id,
            senate_name, role_id, channel_id
        ) = bill

        if guild_id != interaction.guild_id:
            await interaction.followup.send(
                "That nut does not exist in this server."
            )
            return

        # Verify that the user has permission to close the bill
        is_admin = is_moderator(interaction)
        is_author = interaction.user.id == author_id
        is_senator = role_id in [
            role.id for role in interaction.user.roles
        ]

        if not (is_admin or (is_author and is_senator)):
            await interaction.followup.send(
                "You do not have permission to close this nut."
            )
            return

        if status != "open":
            await interaction.followup.send(
                "This nut is already closed."
            )
            return

        # Close the bill in the database
        close_bill(bill_id)

        # Retrieve and update the original Discord message
        channel = interaction.guild.get_channel(channel_id)

        try:
            if channel is None or message_id is None:
                raise ValueError("Bill message unavailable.")

            message = await channel.fetch_message(message_id)

            # Disable all voting buttons
            view = VotingView()

            for button in view.children:
                button.disabled = True

            await message.edit(
                embed=build_bill_embed(bill_id),
                view=view
            )

        except (discord.HTTPException, ValueError):
            await interaction.followup.send(
                f"Nut #{bill_number} was closed, but its "
                "Discord message could not be updated."
            )
            return

        await interaction.followup.send(
            f"Nut #{bill_number} has been successfully closed!"
        )

# Display previously submitted bills for a senate
@bill_group.command(
    name="list",
    description="Display nuts belonging to a senate."
)
@app_commands.guild_only()
@app_commands.describe(
    senate_id="Select a senate.",
    status="Filter nuts by voting status."
)
@app_commands.choices(status=[
    app_commands.Choice(name="All", value="all"),
    app_commands.Choice(name="Open", value="open"),
    app_commands.Choice(name="Closed", value="closed")
])
async def bill_list(
    interaction: discord.Interaction,
    senate_id: int,
    status: str = "all"
):
    # Retrieve and validate the senate
    senate = get_senate(interaction.guild_id, senate_id)

    if senate is None:
        await interaction.response.send_message(
            "That senate does not exist.",
            ephemeral=True
        )
        return

    senate_id, senate_name, role_id, channel_id = senate

    # Verify access to the senate
    is_admin = is_moderator(interaction)
    is_senator = role_id in [
        role.id for role in interaction.user.roles
    ]

    if not (is_admin or is_senator):
        await interaction.response.send_message(
            "You are not a member of this senate.",
            ephemeral=True
        )
        return

    # Retrieve the matching bills
    bills = get_bills(senate_id, status)

    if not bills:
        await interaction.response.send_message(
            "No matching nuts were found.",
            ephemeral=True
        )
        return

    # Display bills with links to their original messages
    embeds = []

    for start in range(0, len(bills), 10):
        embed = discord.Embed(
            title=f"{senate_name} | Nuts",
            description=f"Filter: {status.capitalize()}",
            color=discord.Color.blue()
        )

        for bill_id, title, bill_status, message_id, channel_id in bills[start:start + 10]:

            # Retrieve the senate-specific bill number
            bill_number = get_bill_number(bill_id)

            message_url = (
                f"https://discord.com/channels/"
                f"{interaction.guild_id}/{channel_id}/{message_id}"
            )

            embed.add_field(
                name=f"Nut #{bill_number} - {title[:200]}",
                value=(
                    f"Status: {bill_status.capitalize()}\n"
                    f"[View Nut]({message_url})"
                ),
                inline=False
            )

        embeds.append(embed)

    await interaction.response.send_message(
        embed=embeds[0],
        ephemeral=True
    )

    for embed in embeds[1:]:
        await interaction.followup.send(
            embed=embed,
            ephemeral=True
        )
# Suggest senates the user is authorized to view
@bill_list.autocomplete("senate_id")
async def bill_list_autocomplete(
    interaction: discord.Interaction,
    current: str
):
    senates = get_senates(interaction.guild_id)
    user_roles = [role.id for role in interaction.user.roles]
    is_admin = is_moderator(interaction)

    choices = []

    for senate_id, name, role_id, channel_id in senates:

        if not (is_admin or role_id in user_roles):
            continue

        if str(current).lower() in name.lower():
            choices.append(
                app_commands.Choice(
                    name=name,
                    value=senate_id
                )
            )

    return choices[:25]

# Reuse senate autocomplete for closing bills
bill_close.autocomplete("senate_id")(
    bill_list_autocomplete
)

# Allow moderators to repair a bill's Discord message
@bill_group.command(
    name="refresh",
    description="Refresh a nut's message and voting buttons."
)
@app_commands.guild_only()
@app_commands.check(is_moderator)
@app_commands.describe(
    senate_id="Select the senate.",
    bill_number="The nut number to refresh."
)
async def bill_refresh(
    interaction: discord.Interaction,
    senate_id: int,
    bill_number: int
):
    await interaction.response.defer(ephemeral=True)

    async with vote_lock:

        # Verify that the senate belongs to this server
        senate = get_senate(interaction.guild_id, senate_id)

        if senate is None:
            await interaction.followup.send(
                "That senate does not exist."
            )
            return

        # Retrieve the bill using its senate-specific number
        bill_id = get_bill_id(senate_id, bill_number)

        if bill_id is None:
            await interaction.followup.send(
                "That nut does not exist."
            )
            return

        bill = get_bill(bill_id)

        if bill is None:
            await interaction.followup.send(
                "Nut information could not be retrieved."
            )
            return

        (
            bill_id, senate_id, author_id, title,
            description, message_id, status, guild_id,
            senate_name, role_id, channel_id
        ) = bill

        # Close the bill if its voting deadline has expired
        deadline = get_bill_deadline(bill_id)

        if (
            status == "open"
            and deadline is not None
            and time.time() >= deadline
        ):
            close_bill(bill_id)
            status = "closed"

        # Retrieve the original bill message
        try:
            channel = interaction.guild.get_channel(channel_id)

            if channel is None or message_id is None:
                raise ValueError("Bill message unavailable.")

            message = await channel.fetch_message(message_id)

            # Reconstruct the voting buttons
            view = VotingView()

            if status != "open":
                for button in view.children:
                    button.disabled = True

            # Rebuild the message using current database information
            await message.edit(
                embed=build_bill_embed(bill_id),
                view=view
            )

        except (discord.HTTPException, ValueError) as error:
            print(f"Unable to refresh bill {bill_id}: {error}")

            await interaction.followup.send(
                "Unable to refresh the nut. Its message may "
                "have been deleted or permissions may be missing."
            )
            return

    # Confirm that the message was successfully refreshed
    await interaction.followup.send(
        f"Nut #{bill_number} has been successfully refreshed!"
    )


# Reuse moderator senate autocomplete
bill_refresh.autocomplete("senate_id")(
    admin_senate_autocomplete
)

# Handle errors produced by slash commands
@bot.tree.error
async def on_app_command_error(
    interaction: discord.Interaction,
    error: app_commands.AppCommandError
):
    # Handle insufficient command permissions
    if isinstance(error, app_commands.CheckFailure):
        message = "You do not have permission to use this command."

    else:
        # Log unexpected errors for debugging
        print(f"Command error: {error}")
        message = "An unexpected error occurred."

    # Respond appropriately depending on interaction status
    if interaction.response.is_done():
        await interaction.followup.send(
            message,
            ephemeral=True
        )
    else:
        await interaction.response.send_message(
            message,
            ephemeral=True
        )

# Test command to verify that slash commands work
@bot.tree.command(name='ping', description="Check if SenateBot is responding.")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message("Pong!")

@bot.tree.command(name="version", description="bot version")
async def ver(interaction: discord.Interaction):
    await interaction.response.send_message(f"Version: {COMMIT}")

# Initialize the database and start the bot
initialize_database()
bot.run(TOKEN)

