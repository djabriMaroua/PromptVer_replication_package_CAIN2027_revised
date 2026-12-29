#!/bin/sh
# Pre-push: optional validation
exec __PV_PYTHON__ -m interfaces.hooks.pre_push run
