#!/bin/sh
# Pre-rebase: safety check
exec __PV_PYTHON__ -m interfaces.hooks.pre_rebase run "$@"
