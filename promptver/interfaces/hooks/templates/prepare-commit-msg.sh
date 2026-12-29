#!/bin/sh
# Prepare-commit-msg: optionally enhance message
exec __PV_PYTHON__ -m interfaces.hooks.prepare_commit_msg run "$@"
