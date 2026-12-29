#!/bin/sh
# Post-merge: update version graph
exec __PV_PYTHON__ -m interfaces.hooks.post_merge run
