#!/bin/sh
# Pre-commit hook: validate prompt changes and risk
exec __PV_PYTHON__ -m interfaces.hooks.pre_commit run
