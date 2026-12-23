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


import sqlite3
import time

DATABASE_NAME = "__YOUR_DATABASE_PATH__"

# Maximum voting inactivity before a bill closes
VOTING_TIMEOUT = 12 * 60 * 60


# Initialize the database and create the required tables
def initialize_database():
    with sqlite3.connect(DATABASE_NAME) as connection:
        cursor = connection.cursor()

        # Senate information
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS senates (
                senate_id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                role_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                UNIQUE(guild_id, name)
            )
        """)

        # Bill information
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS bills (
                bill_id INTEGER PRIMARY KEY AUTOINCREMENT,
                senate_id INTEGER NOT NULL,
                author_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                message_id INTEGER,
                status TEXT NOT NULL DEFAULT 'open',
                FOREIGN KEY (senate_id)
                    REFERENCES senates(senate_id)
            )
        """)

        # Senator votes
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS votes (
                bill_id INTEGER NOT NULL,
                voter_id INTEGER NOT NULL,
                vote TEXT NOT NULL
                    CHECK(vote IN ('yea', 'nay', 'abstain')),
                PRIMARY KEY (bill_id, voter_id),
                FOREIGN KEY (bill_id)
                    REFERENCES bills(bill_id)
            )
        """)

        # Upgrade existing databases to store individual bill channels
        cursor.execute("PRAGMA table_info(bills)")
        columns = [column[1] for column in cursor.fetchall()]

        if "channel_id" not in columns:
            cursor.execute("""
                ALTER TABLE bills
                ADD COLUMN channel_id INTEGER
            """)

            # Preserve the original channels of existing bills
            cursor.execute("""
                UPDATE bills
                SET channel_id = (
                    SELECT senates.channel_id
                    FROM senates
                    WHERE senates.senate_id = bills.senate_id
                )
            """)

        # Store server-specific bot settings
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS guild_settings (
                guild_id INTEGER PRIMARY KEY,
                moderator_role_id INTEGER NOT NULL
            )
        """)

        # Upgrade existing databases to support senate-specific bill numbers
        cursor.execute("PRAGMA table_info(bills)")
        columns = [column[1] for column in cursor.fetchall()]

        if "bill_number" not in columns:

            cursor.execute("""
                ALTER TABLE bills
                ADD COLUMN bill_number INTEGER
            """)

            # Assign existing bills numbers within their respective senates
            cursor.execute("""
                UPDATE bills
                SET bill_number = (
                    SELECT COUNT(*)
                    FROM bills AS previous
                    WHERE previous.senate_id = bills.senate_id
                    AND previous.bill_id <= bills.bill_id
                )
            """)

        # Prevent duplicate bill numbers within the same senate
        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS unique_senate_bill_number
            ON bills (senate_id, bill_number)
        """)

        # Upgrade existing databases to support voting deadlines
        cursor.execute("PRAGMA table_info(bills)")
        columns = [column[1] for column in cursor.fetchall()]

        if "last_activity" not in columns:

            cursor.execute("""
                ALTER TABLE bills
                ADD COLUMN last_activity INTEGER
            """)

            # Give existing bills a fresh inactivity countdown
            cursor.execute("""
                UPDATE bills
                SET last_activity = ?
            """, (int(time.time()),))

        connection.commit()

    print("Database initialized successfully.")

# Create a new senate in the database
def create_senate(guild_id, name, role_id, channel_id):
    try:
        with sqlite3.connect(DATABASE_NAME) as connection:
            connection.execute("""
                INSERT INTO senates (guild_id, name, role_id, channel_id)
                VALUES (?, ?, ?, ?)
            """, (guild_id, name, role_id, channel_id))

        return True

    except sqlite3.IntegrityError:
        return False


# Retrieve all senates belonging to a Discord server
def get_senates(guild_id):
    with sqlite3.connect(DATABASE_NAME) as connection:
        cursor = connection.execute("""
            SELECT senate_id, name, role_id, channel_id
            FROM senates
            WHERE guild_id = ?
        """, (guild_id,))

        return cursor.fetchall()

# Retrieve a specific senate within a Discord server
def get_senate(guild_id, senate_id):
    with sqlite3.connect(DATABASE_NAME) as connection:
        cursor = connection.execute("""
            SELECT senate_id, name, role_id, channel_id
            FROM senates
            WHERE guild_id = ? AND senate_id = ?
        """, (guild_id, senate_id))

        return cursor.fetchone()


# Create a bill with its own number and inactivity timer
def create_bill(senate_id, author_id, title, description):
    with sqlite3.connect(DATABASE_NAME) as connection:

        connection.execute("PRAGMA foreign_keys = ON")

        # Prevent duplicate bill numbers
        connection.execute("BEGIN IMMEDIATE")

        # Determine the next bill number for this senate
        cursor = connection.execute("""
            SELECT COALESCE(MAX(bill_number), 0) + 1
            FROM bills
            WHERE senate_id = ?
        """, (senate_id,))

        bill_number = cursor.fetchone()[0]

        # Record when the bill was created
        last_activity = int(time.time())

        # Create the bill with its original channel and timer
        cursor = connection.execute("""
            INSERT INTO bills (
                senate_id,
                author_id,
                title,
                description,
                bill_number,
                last_activity,
                channel_id
            )
            VALUES (?, ?, ?, ?, ?, ?, (
                SELECT channel_id
                FROM senates
                WHERE senate_id = ?
            ))
        """, (
            senate_id,
            author_id,
            title,
            description,
            bill_number,
            last_activity,
            senate_id
        ))

        return cursor.lastrowid


# Associate a bill with its Discord message
def set_bill_message(bill_id, message_id):
    with sqlite3.connect(DATABASE_NAME) as connection:
        connection.execute("""
            UPDATE bills
            SET message_id = ?
            WHERE bill_id = ?
        """, (message_id, bill_id))

# Retrieve a bill and its associated senate information
def get_bill(bill_id):
    with sqlite3.connect(DATABASE_NAME) as connection:
        cursor = connection.execute("""
            SELECT bills.bill_id, bills.senate_id,
                   bills.author_id, bills.title,
                   bills.description, bills.message_id,
                   bills.status, senates.guild_id,
                   senates.name, senates.role_id,
                   bills.channel_id
            FROM bills
            JOIN senates ON bills.senate_id = senates.senate_id
            WHERE bills.bill_id = ?
        """, (bill_id,))

        return cursor.fetchone()


# Record a vote and reset the inactivity timer when appropriate
def save_vote(bill_id, voter_id, vote):
    with sqlite3.connect(DATABASE_NAME) as connection:

        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("BEGIN IMMEDIATE")

        # Retrieve the user's previous vote
        cursor = connection.execute("""
            SELECT vote
            FROM votes
            WHERE bill_id = ?
            AND voter_id = ?
        """, (bill_id, voter_id))

        previous_vote = cursor.fetchone()

        # Identical votes do not reset the countdown
        if previous_vote is not None:
            if previous_vote[0] == vote:
                return False

        # Insert a new vote or update an existing vote
        connection.execute("""
            INSERT INTO votes (bill_id, voter_id, vote)
            VALUES (?, ?, ?)
            ON CONFLICT(bill_id, voter_id)
            DO UPDATE SET vote = excluded.vote
        """, (bill_id, voter_id, vote))

        # Reset the bill's inactivity countdown
        connection.execute("""
            UPDATE bills
            SET last_activity = ?
            WHERE bill_id = ?
        """, (int(time.time()), bill_id))

        return True


# Retrieve all votes belonging to a bill
def get_votes(bill_id):
    with sqlite3.connect(DATABASE_NAME) as connection:
        cursor = connection.execute("""
            SELECT voter_id, vote
            FROM votes
            WHERE bill_id = ?
            ORDER BY voter_id
        """, (bill_id,))

        return cursor.fetchall()

# Close a bill and prevent further voting
def close_bill(bill_id):
    with sqlite3.connect(DATABASE_NAME) as connection:
        cursor = connection.execute("""
            UPDATE bills
            SET status = 'closed'
            WHERE bill_id = ? AND status = 'open'
        """, (bill_id,))

        return cursor.rowcount > 0

# Retrieve bills belonging to a specific senate
def get_bills(senate_id, status="all"):
    with sqlite3.connect(DATABASE_NAME) as connection:

        query = """
            SELECT bill_id, title, status, message_id, channel_id
            FROM bills
            WHERE senate_id = ?
            AND message_id IS NOT NULL
        """

        parameters = [senate_id]

        # Apply the optional status filter
        if status != "all":
            query += " AND status = ?"
            parameters.append(status)

        query += " ORDER BY bill_id DESC"

        cursor = connection.execute(query, parameters)

        return cursor.fetchall()

# Rename an existing senate
def rename_senate(guild_id, senate_id, new_name):
    try:
        with sqlite3.connect(DATABASE_NAME) as connection:
            cursor = connection.execute("""
                UPDATE senates
                SET name = ?
                WHERE guild_id = ? AND senate_id = ?
            """, (new_name, guild_id, senate_id))

            return cursor.rowcount > 0

    except sqlite3.IntegrityError:
        return False

# Update a senate's assigned role and channel
def edit_senate(guild_id, senate_id, role_id, channel_id):
    with sqlite3.connect(DATABASE_NAME) as connection:

        cursor = connection.execute("""
            UPDATE senates
            SET role_id = ?, channel_id = ?
            WHERE guild_id = ? AND senate_id = ?
        """, (
            role_id,
            channel_id,
            guild_id,
            senate_id
        ))

        return cursor.rowcount > 0

# Set or replace the moderator role for a server
def set_moderator_role(guild_id, role_id):
    with sqlite3.connect(DATABASE_NAME) as connection:

        connection.execute("""
            INSERT INTO guild_settings (
                guild_id, moderator_role_id
            )
            VALUES (?, ?)
            ON CONFLICT(guild_id)
            DO UPDATE SET moderator_role_id = excluded.moderator_role_id
        """, (guild_id, role_id))


# Retrieve the configured moderator role for a server
def get_moderator_role(guild_id):
    with sqlite3.connect(DATABASE_NAME) as connection:

        cursor = connection.execute("""
            SELECT moderator_role_id
            FROM guild_settings
            WHERE guild_id = ?
        """, (guild_id,))

        result = cursor.fetchone()

        # Return None if no moderator role has been configured
        return result[0] if result else None

# Retrieve the displayed number of a bill
def get_bill_number(bill_id):
    with sqlite3.connect(DATABASE_NAME) as connection:

        cursor = connection.execute("""
            SELECT bill_number
            FROM bills
            WHERE bill_id = ?
        """, (bill_id,))

        result = cursor.fetchone()

        return result[0] if result else None


# Retrieve the internal ID using a senate-specific bill number
def get_bill_id(senate_id, bill_number):
    with sqlite3.connect(DATABASE_NAME) as connection:

        cursor = connection.execute("""
            SELECT bill_id
            FROM bills
            WHERE senate_id = ?
            AND bill_number = ?
        """, (senate_id, bill_number))

        result = cursor.fetchone()

        return result[0] if result else None

# Retrieve a bill's internal ID using its Discord message ID
def get_bill_id_from_message(message_id):
    with sqlite3.connect(DATABASE_NAME) as connection:

        cursor = connection.execute("""
            SELECT bill_id
            FROM bills
            WHERE message_id = ?
        """, (message_id,))

        result = cursor.fetchone()

        return result[0] if result else None

# Calculate when a bill should automatically close
def get_bill_deadline(bill_id):
    with sqlite3.connect(DATABASE_NAME) as connection:

        cursor = connection.execute("""
            SELECT last_activity
            FROM bills
            WHERE bill_id = ?
        """, (bill_id,))

        result = cursor.fetchone()

        if result is None:
            return None

        return result[0] + VOTING_TIMEOUT


# Retrieve all published open bills that have expired
def get_expired_bills():
    with sqlite3.connect(DATABASE_NAME) as connection:

        # Calculate the inactivity cutoff
        cutoff = int(time.time()) - VOTING_TIMEOUT

        cursor = connection.execute("""
            SELECT bill_id
            FROM bills
            WHERE status = 'open'
            AND message_id IS NOT NULL
            AND last_activity <= ?
        """, (cutoff,))

        return [row[0] for row in cursor.fetchall()]

# Grab total bills, active (open) bills, and votes for a senate
def get_senate_bill_counts(senate_id):
    with sqlite3.connect(DATABASE_NAME) as connection:

        cursor = connection.execute("""
            SELECT COUNT(*),
                   COALESCE(SUM(CASE WHEN status = 'open' THEN 1 ELSE 0 END), 0)
            FROM bills
            WHERE senate_id = ?
        """, (senate_id,))
        total_bills, open_bills = cursor.fetchone()

        cursor = connection.execute("""
            SELECT COUNT(*)
            FROM votes
            WHERE bill_id IN (
                SELECT bill_id
                FROM bills
                WHERE senate_id = ?
            )
        """, (senate_id,))
        total_votes = cursor.fetchone()[0]

        return (total_bills, open_bills, total_votes)

# Delete a senate only if it contains no bills
def delete_senate(guild_id, senate_id):
    with sqlite3.connect(DATABASE_NAME) as connection:

        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("BEGIN IMMEDIATE")

        # Delete the senate only if it belongs to the server
        # and does not contain any existing bills
        cursor = connection.execute("""
            DELETE FROM senates
            WHERE guild_id = ?
            AND senate_id = ?
            AND NOT EXISTS (
                SELECT 1
                FROM bills
                WHERE bills.senate_id = senates.senate_id
            )
        """, (guild_id, senate_id))

        return cursor.rowcount > 0

# Delete a senate along with all of its bills and votes
def delete_senate_with_bills(guild_id, senate_id):
    with sqlite3.connect(DATABASE_NAME) as connection:

        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("BEGIN IMMEDIATE")

        # Make sure the senate belongs to this server before deleting child rows
        cursor = connection.execute("""
            SELECT 1
            FROM senates
            WHERE guild_id = ? AND senate_id = ?
        """, (guild_id, senate_id))

        if cursor.fetchone() is None:
            return (False, 0, 0, 0)

        cursor = connection.execute("""
            SELECT COUNT(*),
                   COALESCE(SUM(CASE WHEN status = 'open' THEN 1 ELSE 0 END), 0)
            FROM bills
            WHERE senate_id = ?
        """, (senate_id,))
        bills_deleted, open_bills_deleted = cursor.fetchone()

        cursor = connection.execute("""
            DELETE FROM votes
            WHERE bill_id IN (
                SELECT bill_id
                FROM bills
                WHERE senate_id = ?
            )
        """, (senate_id,))
        votes_deleted = cursor.rowcount

        connection.execute("""
            DELETE FROM bills
            WHERE senate_id = ?
        """, (senate_id,))

        cursor = connection.execute("""
            DELETE FROM senates
            WHERE guild_id = ? AND senate_id = ?
        """, (guild_id, senate_id))

        return (
            cursor.rowcount > 0,
            bills_deleted,
            open_bills_deleted,
            votes_deleted
        )

# Remove a bill that failed to publish to Discord
def delete_unpublished_bill(bill_id):
    with sqlite3.connect(DATABASE_NAME) as connection:

        connection.execute("PRAGMA foreign_keys = ON")

        # Only delete bills that have never been linked to a message
        cursor = connection.execute("""
            DELETE FROM bills
            WHERE bill_id = ?
            AND message_id IS NULL
            AND NOT EXISTS (
                SELECT 1
                FROM votes
                WHERE votes.bill_id = bills.bill_id
            )
        """, (bill_id,))

        return cursor.rowcount > 0
