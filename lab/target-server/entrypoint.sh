#!/bin/sh
set -eu

: "${SSH_PASSWORD:=lab-only-change-this-password}"
echo "opspilot:${SSH_PASSWORD}" | chpasswd
sed -i 's/^#PasswordAuthentication yes/PasswordAuthentication yes/' /etc/ssh/sshd_config
sed -i -E 's/^[[:space:]#]*PasswordAuthentication[[:space:]]+.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
sed -i 's/^#PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config
mkdir -p /tmp/opspilot-cache
dd if=/dev/zero of=/tmp/opspilot-cache/sample-cache.bin bs=1M count=8 2>/dev/null
nginx
exec /usr/sbin/sshd -D -e
