#!/usr/bin/env python3
# sudo apt-get install python3-gpiod
# pip install gpiod
from time import monotonic, sleep
import subprocess
import gpiod
from gpiod.line import Direction, Value, Bias

# Starts the ROS stack (krabi_color.service) ONCE, at boot, with or without the tirette, then
# watches the poweroff and restart buttons. Inserting the tirette no longer restarts ROS: to
# restart it (between two matches, after changing the colour), use the restart button, or
# RESTART COLOR on the GUI.
#
# --- BCM GPIO numbers (Pi 5: 40-pin header on gpiochip4) ---
# BOARD 36 -> BCM 16  (poweroff) — owned exclusively by this script
# BOARD 32 -> BCM 12  (restart ROS) — owned exclusively by this script
# The tirette (BOARD 38 -> BCM 20) is read by gpio.py only.
poweroff_chan = 16
restart_chan = 12

# The restart button does not know whether a match is running (the GUI does): a long press is
# needed, so that a knock cannot restart ROS during a match.
RESTART_PRESS_S = 2.0

GPIO_CHIP = "/dev/gpiochip4"  # Pi 5: 40-pin header is on gpiochip4 (pinctrl-rp1)

chip = gpiod.Chip(GPIO_CHIP)

def read_button(chan, consumer):
    """True when released (pull-up = high), False when pressed."""
    with chip.request_lines(
        config={chan: gpiod.LineSettings(direction=Direction.INPUT, bias=Bias.PULL_UP)},
        consumer=consumer
    ) as req:
        return req.get_value(chan) == Value.ACTIVE

def read_poweroff():
    return read_button(poweroff_chan, "start_ros_poweroff")

def start_FoxGloveBridge():
    print("ros2 launch foxglove_bridge foxglove_bridge_launch.xml port:=8765")
    subprocess.Popen("ros2 launch foxglove_bridge foxglove_bridge_launch.xml port:=8765".split())
    sleep(2)

def startRos():
    # "start", not "restart": does nothing if ROS already runs. krabi.service restarts this
    # script if it crashes; that must never restart ROS during a match.
    print("sudo systemctl start krabi_color")
    subprocess.Popen("sudo systemctl start krabi_color".split())

def restartRos():
    print("sudo systemctl restart krabi_color")
    subprocess.Popen("sudo systemctl restart krabi_color".split())

def turn_off_robot():
    print("Poweroff!!!")
    subprocess.Popen(
        "sudo /usr/sbin/shutdown -h now".split(), stdout=subprocess.PIPE
    ).communicate()

def checkPowerOff():
    try:
        if not read_poweroff():
            turn_off_robot()
    except OSError:
        pass  # retry next cycle

restart_pressed_since = None  # None: released, or already used (wait for release)
restart_done = False

def checkRestart():
    global restart_pressed_since, restart_done
    try:
        pressed = not read_button(restart_chan, "start_ros_restart")
    except OSError:
        return  # retry next cycle
    if not pressed:
        restart_pressed_since, restart_done = None, False
    elif restart_pressed_since is None:
        restart_pressed_since = monotonic()
    elif not restart_done and monotonic() - restart_pressed_since >= RESTART_PRESS_S:
        restart_done = True  # once per press
        restartRos()

if __name__ == '__main__':
    try:
        #start_FoxGloveBridge()
        startRos()
        while True:
            sleep(0.1)
            checkPowerOff()
            checkRestart()

    finally:
        chip.close()
