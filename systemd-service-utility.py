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

import argparse
import getpass
import sys
import os
import subprocess

SERVICE_NAME = "senatebot.service"
def install_service(root_run_dir_path: str, user: str, env_path: str) -> bool:

    print(f"Elevated privelege to user: {getpass.getuser()}")
    print("Installing the service.")
    ExecStart = f"{sys.executable} main.py"
    WorkingDirectory = root_run_dir_path
    if not os.path.isfile("senatebot.service"):
        print("senatebot.service does not exist.")
        return False
    
    FILEservice = open(SERVICE_NAME, "r")
    data = FILEservice.read()
    FILEservice.close()
    data = data.replace("__USER__", user)
    data = data.replace("__EXEC_START__", ExecStart)
    data = data.replace("__ROOT_RUN_DIR__", WorkingDirectory)
    data = data.replace("__ENV_FILE__", env_path)
    FILEservice = open(SERVICE_NAME+".tmp", "w")
    FILEservice.write(data)
    FILEservice.close()
    os.rename(SERVICE_NAME+".tmp", "/etc/systemd/system/"+SERVICE_NAME)
    print(SERVICE_NAME+".tmp -> /etc/systemd/system/"+SERVICE_NAME)
    return True

def enable_service():
    print("Enabling the service...")
    subprocess.run(["sudo", "systemctl", "enable", SERVICE_NAME], check=True)
    
def stop_service():

    print("Stopping the service...")
    subprocess.run(["sudo", "systemctl", "stop", SERVICE_NAME], check=True)
    
def start_service():

    print("Starting the service...")
    subprocess.run(["sudo", "systemctl", "start", SERVICE_NAME], check=True)

def daemon_reload():
    print("Daemon-reload...")
    subprocess.run(["sudo", "systemctl", "daemon-reload"], check=True)
    
def restart_service():
    stop_service()
    daemon_reload()
    start_service()

    
parser = argparse.ArgumentParser(description="senatebot Service helper (for elevated priveleges)")
group = parser.add_mutually_exclusive_group(required=True)
group.add_argument('--start', action='store_true', help='Start the service')
group.add_argument('--stop', action='store_true', help='Stop the service')
group.add_argument('--restart', action='store_true', help='Restart the service')
group.add_argument('--enable', action='store_true', help='Enable the service')
group.add_argument('--install', nargs=3, metavar=('ARG1', 'ARG2', 'ARG3'), help='Install the service')

args = parser.parse_args()

if args.start:
    start_service()
elif args.stop:
    stop_service()
elif args.restart:
    restart_service()
elif args.enable:
    enable_service()
elif args.install:
    arg1, arg2, arg3 = args.install
    install_service(arg1, arg2, arg3)
