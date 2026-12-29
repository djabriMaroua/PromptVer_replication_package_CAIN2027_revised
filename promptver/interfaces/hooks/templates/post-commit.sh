#!/bin/sh
# Post-commit: store version metadata in Git Notes
exec __PV_PYTHON__ -m interfaces.hooks.post_commit run
