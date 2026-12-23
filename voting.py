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
import asyncio
import time
from database import (
    get_bill, save_vote,
    get_votes,
    get_bill_id_from_message,
    get_bill_number,
    get_bill_deadline
)

# Prevent simultaneous votes from interfering with message updates
vote_lock = asyncio.Lock()

# Display labels for vote values
VOTE_LABELS = {
    "yea": "Yea",
    "nay": "Neigh",
    "abstain": "Abstain"
}

# Construct the bill embed using current database information
def build_bill_embed(bill_id):
    bill = get_bill(bill_id)

    (
        bill_id, senate_id, author_id, title,
        description, message_id, status, guild_id,
        senate_name, role_id, channel_id
    ) = bill

    votes = get_votes(bill_id)

    # Separate voters into their respective categories
    vote_groups = {
        "yea": [],
        "nay": [],
        "abstain": []
    }

    for voter_id, vote in votes:
        vote_groups[vote].append(f"<@{voter_id}>")

    # Change the embed color depending on the bill's status
    embed = discord.Embed(
        title=title,
        description=(
        description if len(description) <= 2500
        else description[:2497] + "..."
        ),
        color=(
            discord.Color.blue()
            if status == "open"
            else discord.Color.dark_gray()
        )
    )

    # Retrieve the senate-specific bill number
    bill_number = get_bill_number(bill_id)

    # Display the bill number instead of the internal ID
    embed.set_author(
        name=f"{senate_name} | Nut #{bill_number}"
    )

    embed.add_field(
        name="Proposed By",
        value=f"<@{author_id}>",
        inline=False
    )

    # Display vote counts and voter names
    for vote, voters in vote_groups.items():
        displayed = []
        length = 0

        for voter in voters:
            if length + len(voter) + 1 > 900:
                break

            displayed.append(voter)
            length += len(voter) + 1

        value = "\n".join(displayed) or "None"

        if len(displayed) < len(voters):
            value += f"\n+ {len(voters) - len(displayed)} more"

        embed.add_field(
            name=f"{VOTE_LABELS[vote]} ({len(voters)})",
            value=value,
            inline=True
        )

    # Display the inactivity deadline for open bills
    if status == "open":

        deadline = get_bill_deadline(bill_id)

        if deadline is not None:
            embed.add_field(
                name="Automatic Closing",
                value=(
                    f"Closes: <t:{deadline}:R>\n"
                    f"Deadline: <t:{deadline}:F>\n"
                    "Resets after every new or changed vote."
                ),
                inline=False
            )

    embed.set_footer(text=f"Voting Status: {status.capitalize()}")

    return embed


# Handle voting button interactions
async def handle_vote(interaction, vote):
    await interaction.response.defer(ephemeral=True, thinking=True)

    async with vote_lock:

        # Identify the bill using its Discord message ID
        bill_id = get_bill_id_from_message(
            interaction.message.id
        )

        if bill_id is None:
            await interaction.followup.send("Nut not found.")
            return

        bill = get_bill(bill_id)

        if bill is None:
            await interaction.followup.send("Nut not found.")
            return

        (
            bill_id, senate_id, author_id, title,
            description, message_id, status, guild_id,
            senate_name, role_id, channel_id
        ) = bill

        # Verify that the interaction belongs to the correct bill
        if (
            interaction.guild_id != guild_id
            or interaction.channel_id != channel_id
            or interaction.message.id != message_id
        ):
            await interaction.followup.send("Invalid nut message.")
            return

        # Prevent voting on closed bills
        if status != "open":
            await interaction.followup.send("This nut is closed.")
            return

        # Prevent voting after the inactivity deadline
        deadline = get_bill_deadline(bill_id)

        if deadline is not None and time.time() >= deadline:
            await interaction.followup.send(
                "The voting deadline for this nut has expired."
            )
            return

        # Verify that the voter belongs to the correct senate
        if role_id not in [role.id for role in interaction.user.roles]:
            await interaction.followup.send(
                "You are not a member of this senate."
            )
            return

        # Record the vote and determine whether it changed
        vote_changed = save_vote(
            bill_id,
            interaction.user.id,
            vote
        )

        # Prevent identical votes from resetting the countdown
        if not vote_changed:
            await interaction.followup.send(
                f"You have already voted **{VOTE_LABELS[vote]}**. "
                "The countdown has not been reset."
            )
            return

        await interaction.message.edit(
            embed=build_bill_embed(bill_id)
        )

        await interaction.followup.send(
            f"Your vote has been recorded as **{VOTE_LABELS[vote]}**."
        )


# Persistent voting buttons
class VotingView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Yea",
        style=discord.ButtonStyle.success,
        custom_id="senate_vote_yea"
    )
    async def yea(self, interaction, button):
        await handle_vote(interaction, "yea")

    @discord.ui.button(
        label="Neigh",
        style=discord.ButtonStyle.danger,
        custom_id="senate_vote_nay"
    )
    async def nay(self, interaction, button):
        await handle_vote(interaction, "nay")

    @discord.ui.button(
        label="Abstain",
        style=discord.ButtonStyle.secondary,
        custom_id="senate_vote_abstain"
    )
    async def abstain(self, interaction, button):
        await handle_vote(interaction, "abstain")
