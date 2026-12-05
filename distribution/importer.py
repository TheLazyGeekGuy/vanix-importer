#!/usr/bin/env python3
"""Run the unpacked source distribution."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'src'))
from import_library import cli
cli()
