"""Compatibility module for pre-adapter snapshot callers."""

import sys

from practice2bench.harness.codex import config

sys.modules[__name__] = config
