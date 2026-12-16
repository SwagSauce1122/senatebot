#!/usr/bin/python3
# MIT License
#
# Copyright (c) 2025 SwagSauce1122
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


import subprocess
import argparse
import json
import os
from datetime import datetime
import shutil
import sys
import getpass
import sqlite3
import logging


mainpy = "main.py"
databasepy = "database.py"
votingpy = "voting.py"
g_user = getpass.getuser()

G_DEBUG = True

def print_debug(text: str):
    if G_DEBUG == False:
        return
    else:
        print(text)

def is_db_empty(db_connection: sqlite3.Connection) -> bool:
    db_cursor = db_connection.cursor()
    db_cursor.execute("""
    SELECT COUNT(*) 
    FROM sqlite_master 
    WHERE type = 'table' AND name NOT LIKE 'sqlite_%';
    """)

    count = db_cursor.fetchone()[0]
    print_debug(count)
    if count == 0:
        return True
    else:
        return False


def initialize_db_tables(db_connection: sqlite3.Connection):
    db_cursor = db_connection.cursor()
    db_cursor.execute("PRAGMA foreign_keys = ON;")
    db_cursor.execute("""
    CREATE TABLE IF NOT EXISTS guilds (
        guild_id TEXT PRIMARY KEY,
        guild_name TEXT NOT NULL,
        guild_size INTEGER DEFAULT 0,
        bot_is_enabled BOOLEAN DEFAULT 1,
        max_triggers INTEGER DEFAULT 50 CHECK (max_triggers BETWEEN 1 AND 50),
        owner_id TEXT,
        joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 2. Reactions / Triggers Table
    db_cursor.execute("""
    CREATE TABLE IF NOT EXISTS reactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        guild_id TEXT NOT NULL,
        trigger_phrase TEXT NOT NULL,
        response_phrase TEXT NOT NULL,
        FOREIGN KEY (guild_id) REFERENCES guilds(guild_id) ON DELETE CASCADE,
        UNIQUE(guild_id, trigger_phrase)
    );
    """)

    db_cursor.execute("""
    CREATE TRIGGER IF NOT EXISTS add_default_reaction_on_guild_insert
    AFTER INSERT ON guilds
    BEGIN
        INSERT OR IGNORE INTO reactions (guild_id, trigger_phrase, response_phrase)
        VALUES (NEW.guild_id, 'nuts', '<:nuts:1424932626023841893>');
    END;
    """)

    db_cursor.execute("""
    CREATE TABLE ignored_channels (
    channel_id TEXT NOT NULL,
    guild_id TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (guild_id, channel_id),
    FOREIGN KEY (guild_id) REFERENCES guilds(guild_id) ON DELETE CASCADE
    );
    """)
    
    db_connection.commit()
    print_debug("initialize_db_tables: Database initialized.")
    
    
def create_db_sqlite3(path: str) -> bool:
    db_connection = sqlite3.connect(path);
    if is_db_empty(db_connection) == True:
        initialize_db_tables(db_connection)
        db_connection.close()
        print_debug("create_db_sqlite3: Database initialized.")
        return True
    else:
        db_connection.close()
        print_debug("create_db_sqlite3: Nothing done. Database already exists.")
        return False
    

def ask_yes_no(question: str) -> bool:
    while True:
        answer = input(f"{question} [Y/N]: ").strip().lower()
        if answer in ['y', 'yes']:
            return True
        elif answer in ['n', 'no']:
            return False
        else:
            print("Please enter Y or N.")

def install_systemd_service(root_run_dir_path: str, user: str):
    subprocess.run(["sudo", "python3", "systemd-service-utility.py", "--install", root_run_dir_path, user], check=True)

def stop_systemd_service():
    subprocess.run(["sudo", "python3", "systemd-service-utility.py", "--stop"], check=True)

def start_systemd_service():
    subprocess.run(["sudo", "python3", "systemd-service-utility.py", "--start"], check=True)

def enable_systemd_service():
    subprocess.run(["sudo", "python3", "systemd-service-utility.py", "--enable"], check=True)
    
def get_current_commit_hash():
    try:
        commit_hash = subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], 
            stderr=subprocess.STDOUT
        ).strip().decode('utf-8')
        return commit_hash
    except subprocess.CalledProcessError:
        return None


g_run_dir_path = "run_dir_path"
g_env_file_path = "env_file_path"
g_sqlite3_db_path = "sqlite3_db_path"
g_sqlite3_no_db_path = "sqlite3_no_db_path"
def is_config_valid(config_file: str) -> bool:
    
    FILE = open(config_file,"r")
    config_json = FILE.read()
    config = json.loads(config_json)
    allowed = {g_env_file_path, g_run_dir_path, g_sqlite3_db_path, g_sqlite3_no_db_path}
    if set(config) <= allowed:
        return True
    
    return False

def read_and_format_config(conf_path: str) -> dict[str, str]:
    FILEjson = open(conf_path, "r")
    config_content = FILEjson.read()
    config_json_obj = json.loads(config_content)

    data = {}

    # Env file path
    data["env_file_path"] = os.path.expanduser(config_json_obj[g_run_dir_path])
    
    #Step 1: Determine running directory AKA bot root
    data["root_run_dir_path"] = os.path.expanduser(config_json_obj[g_run_dir_path])

    #Step 2: Sqlite database path
    data["sqlite3_db_path"] = os.path.expanduser(config_json_obj[g_sqlite3_db_path])

    #Step 3: true or false
    data["sqlite3_no_db_path"] = os.path.expanduser(config_json_obj[g_sqlite3_no_db_path])

    return data
    
def install_bot(conf_path: str):

    print("Installing...")
    print("Validating config structure.")
    if not is_config_valid(conf_path):
        print("Invalid config")
        return

    print("OK config.")

    config_data = read_and_format_config(conf_path)

    env_file_path = config_data.get("env_file_path")
    root_run_dir_path = config_data.get("root_run_dir_path")
    sqlite3_db_path = config_data.get("sqlite3_db_path")
    sqlite3_no_db_path = config_data.get("sqlite3_no_db_path")

    
    directory_paths = [
        os.path.expanduser(root_run_dir_path+"/database"),
        os.path.expanduser(root_run_dir_path+"/old-versions")
    ]

    for path in directory_paths:
        try:
            os.makedirs(path, exist_ok=True)
            print(f"OK: {path}")
        except PermissionError:
            print(f"Insufficient Permission to create: {path}")
        except OSError as e:
            print(f"Error creating path: {path}: {e}")


    if sqlite3_no_db_path == "false":
        create_db_sqlite3(sqlite3_db_path)
    else:
        create_db_sqlite3(directory_paths[0]+"/"+"database.db")

    
    fd2 = os.open(root_run_dir_path+"/main.py", os.O_WRONLY | os.O_CREAT)
    fd3 = os.open(root_run_dir_path+"/voting.py", os.O_WRONLY | os.O_CREAT)
    fd4 = os.open(root_run_dir_path+"/database.py", os.O_WRONLY | os.O_CREAT)
    os.close(fd2)
    os.close(fd3)
    os.close(fd4)
    
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    os.rename(root_run_dir_path+"/"+mainpy, directory_paths[1]+"/main"+timestamp+".py")
    shutil.copyfile(mainpy, root_run_dir_path+"/"+g_bot_src)
    os.rename(root_run_dir_path+"/"+databasepy, directory_paths[1]+"/database"+timestamp+".py")
    shutil.copyfile(databasepy, root_run_dir_path+"/"+g_bot_src)
    os.rename(root_run_dir_path+"/"+votingpy, directory_paths[1]+"/voting"+timestamp+".py")
    shutil.copyfile(votingpy, root_run_dir_path+"/"+g_bot_src)
    # Horrible code, or not, idk man :(

    # 1: main.py
    # 2: database.py
    # 3: voting.py
    FILEinstalled1 = open(root_run_dir_path+"/"+mainpy, "r")
    FILEinstalled2 = open(root_run_dir_path+"/"+databasepy, "r")
    FILEinstalled3 = open(root_run_dir_path+"/"+votingpy, "r")
    data1 = FILEinstalled1.read()
    data2 = FILEinstalled2.read()
    data3 = FILEinstalled3.read()
    FILEinstalled1.close()
    FILEinstalled2.close()
    FILEinstalled3.close()

    if sqlite3_no_db_path == "false":
        data2 = data2.replace("__YOUR_DATABASE_PATH__", sqlite3_db_path)
    else:
        data2 = data2.replace("__YOUR_DATABASE_PATH__", directory_paths[0]+"/"+"database.db")

    data1 = data1.replace("__VERSION__", get_current_commit_hash())
    FILEinstalled1 = open(root_run_dir_path+"/"+mainpy, "w")
    FILEinstalled2 = open(root_run_dir_path+"/"+databasepy, "w")
    FILEinstalled3 = open(root_run_dir_path+"/"+votingpy, "w")
    
    FILEinstalled1.write(data1)
    FILEinstalled2.write(data2)
    FILEinstalled3.write(data3)
    FILEinstalled1.close()
    FILEinstalled2.close()
    FILEinstalled3.close()
    if ask_yes_no("Do you want to install the bot as a SystemD service?") is True:
        install_systemd_service(root_run_dir_path, g_user)
        if ask_yes_no("Would you like to enable and start the service?") is True:
            enable_systemd_service()
            start_systemd_service()
                
        elif False:
            print("There was an issue installing the SystemD service.")
    elif False:
        print("SystemD service not installed.")
            

def update_bot(conf_path: str):

    print("Deploying update...")
    print("Validating config structure.")
    if not is_config_valid(conf_path):
        print("Invalid config")
        return

    print("OK config.")

    config_data = read_and_format_config(conf_path)
    env_file_path = config_data.get("env_file_path")
    root_run_dir_path = config_data.get("root_run_dir_path")
    sqlite3_db_path = config_data.get("sqlite3_db_path")
    sqlite3_no_db_path = config_data.get("sqlite3_no_db_path")
    
    directory_paths = [
        os.path.expanduser(root_run_dir_path+"/database"),
        os.path.expanduser(root_run_dir_path+"/old-versions")
    ]

    for path in directory_paths:
        if not os.path.isdir(path):            
            print(f"Directory {path} does not exist. Please use --install.")
            return False

    if not (os.path.isfile(root_run_dir_path + "/main.py")
            and os.path.isfile(root_run_dir_path + "/voting.py")
            and os.path.isfile(root_run_dir_path + "/database.py")):
        print("files do not exist, this is not an update operation. Please use --install.")
        return False

    
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    os.rename(root_run_dir_path+"/"+mainpy, directory_paths[1]+"/main"+timestamp+".py")
    shutil.copyfile(mainpy, root_run_dir_path+"/"+g_bot_src)
    os.rename(root_run_dir_path+"/"+databasepy, directory_paths[1]+"/database"+timestamp+".py")
    shutil.copyfile(databasepy, root_run_dir_path+"/"+g_bot_src)
    os.rename(root_run_dir_path+"/"+votingpy, directory_paths[1]+"/voting"+timestamp+".py")
    shutil.copyfile(votingpy, root_run_dir_path+"/"+g_bot_src)
    
    # 1: main.py
    # 2: database.py
    # 3: voting.py
    FILEinstalled1 = open(root_run_dir_path+"/"+mainpy, "r")
    FILEinstalled2 = open(root_run_dir_path+"/"+databasepy, "r")
    FILEinstalled3 = open(root_run_dir_path+"/"+votingpy, "r")
    data1 = FILEinstalled1.read()
    data2 = FILEinstalled2.read()
    data3 = FILEinstalled3.read()
    FILEinstalled1.close()
    FILEinstalled2.close()
    FILEinstalled3.close()

    if sqlite3_no_db_path == "false":
        data2 = data2.replace("__YOUR_DATABASE_PATH__", sqlite3_db_path)
    else:
        data2 = data2.replace("__YOUR_DATABASE_PATH__", directory_paths[0]+"/"+"database.db")

    data1 = data1.replace("__VERSION__", get_current_commit_hash())
    FILEinstalled1 = open(root_run_dir_path+"/"+mainpy, "w")
    FILEinstalled2 = open(root_run_dir_path+"/"+databasepy, "w")
    FILEinstalled3 = open(root_run_dir_path+"/"+votingpy, "w")
    
    FILEinstalled1.write(data1)
    FILEinstalled2.write(data2)
    FILEinstalled3.write(data3)
    FILEinstalled1.close()
    FILEinstalled2.close()
    FILEinstalled3.close()
    
    print(f"Updated to commit: {get_current_commit_hash()}\nBot has been updated successfully.")
    if ask_yes_no("Would you like to restart the service?") is True:
        stop_systemd_service()
        start_systemd_service()
    

parser = argparse.ArgumentParser(description="Bot tool")
parser.add_argument("config_file", type=str, nargs='?', help="Path to the config file (required for most operations)")

group = parser.add_mutually_exclusive_group(required=True)
group.add_argument('--install', action='store_true', help="Run installation")
group.add_argument('--update', action='store_true', help="Run update")
group.add_argument('--usage', action='store_true', help="A more in depth explanation of the options.")
group.add_argument('--stopservice', action='store_true', help="Stop service")
group.add_argument('--startservice', action='store_true', help="Start service")

args = parser.parse_args()

if args.stopservice:
    stop_systemd_service()
    sys.exit(0)
if args.startservice:
    start_systemd_service()
    sys.exit(0)

if args.usage:
    print(f"{sys.argv[0]}\n")
    print("     --install     Will install the bot for the first time on your system in the way it's intended to run. Assumes you are on linux with SystemD.")
    print("     --update      Will update already installed bot. Works almost just like --install, just that it wont ask to install the service.")
    print("     --usage       Display this message.\n")
    sys.exit(0)

if not args.config_file:
    parser.error("A config file is required. Please check example-config.json for an example.")

conf_path = args.config_file


if args.install:
    install_bot(conf_path)
elif args.update:
    update_bot(conf_path)
