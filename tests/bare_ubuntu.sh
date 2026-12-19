#!/bin/bash
# CI: what a new user gets. In an empty Ubuntu 24.04 container, run setup.sh as a normal user, then the smoke test.
# /src = the repository (read only), /ci = where screenshots and logs go.
set -e
apt-get update -qq
apt-get install -y -qq sudo >/dev/null
useradd -m -s /bin/bash tester
echo "tester ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/tester
cp -r /src /home/tester/GDrone
chown -R tester: /home/tester/GDrone /ci

su - tester -c 'cd GDrone && ./setup.sh'
echo "=== setup.sh a second time: safe to repeat, and it keeps what it chose before"
su - tester -c 'cd GDrone && cp external/gdrone.env /tmp/first.env && ./setup.sh && diff /tmp/first.env external/gdrone.env'
echo "=== a user who already has PX4 and a workspace in the home folder (nothing remembered yet): it must use them"
su - tester -c 'ln -s ~/GDrone/external/PX4-Autopilot ~/PX4-Autopilot && ln -s ~/GDrone ~/uav_ws && cd GDrone && rm external/gdrone.env && ./setup.sh'
su - tester -c 'cat GDrone/external/gdrone.env && grep -q "PX4_DIR=/home/tester/PX4-Autopilot" GDrone/external/gdrone.env && grep -q "PX4_MSGS_WS=/home/tester/uav_ws" GDrone/external/gdrone.env && grep -q "UXRCE_BIN=/home/tester/uav_ws" GDrone/external/gdrone.env'
echo "=== paths given by hand, and a wrong one must stop with an error"
su - tester -c 'cd GDrone && ./setup.sh --px4 ~/PX4-Autopilot --agent ~/uav_ws --msgs ~/uav_ws > /tmp/given.log 2>&1' || { cat /tmp/given.log; exit 1; }
su - tester -c 'cd GDrone && ! ./setup.sh --agent /nonexistent'
su - tester -c 'cd GDrone && ./run.sh --list | head -5'

apt-get install -y -qq xvfb xauth >/dev/null     # a virtual screen, only for this test
su - tester -c 'cd GDrone && QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1280x800x24" bash tests/smoke_test.sh /ci'
