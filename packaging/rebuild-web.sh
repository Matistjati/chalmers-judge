#!/usr/bin/env bash
# Stop if the build fails, rather than reinstalling the previous package.
set -e
set -v

sudo ls > /dev/null
./build-web.sh
# Keep configuration files that were edited on this machine, rather than asking about them.
sudo dpkg -i --force-confdef --force-confold omogenjudge-web.deb
sudo service omogenjudge-web restart
