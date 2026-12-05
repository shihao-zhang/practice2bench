"""Compatibility module for the original native process adapter."""

import sys

from practice2bench.harness.codex import process

sys.modules[__name__] = process
