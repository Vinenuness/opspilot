#!/bin/sh
set -eu

nginx -s quit
sleep 1
nginx
