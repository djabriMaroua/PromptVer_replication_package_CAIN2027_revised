#!/usr/bin/env python3
"""Standalone hook installer."""

import sys
from pathlib import Path

# Add project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from interfaces.hooks.install import install_hooks

def main():
    repo = Path.cwd()
    installed = install_hooks(repo)
    print("Installed:", installed)

if __name__ == "__main__":
    main()
