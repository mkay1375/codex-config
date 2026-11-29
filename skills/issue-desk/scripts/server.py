#!/usr/bin/env python3
"""Keep existing Issue Desk launch commands working with Review Desk."""
from pathlib import Path
import runpy


if __name__ == '__main__':
    target = Path(__file__).resolve().parents[2] / 'review-desk' / 'scripts' / 'server.py'
    if not target.is_file():
        raise SystemExit('Review Desk is missing. Update the complete skills checkout before starting Issue Desk.')
    runpy.run_path(str(target), run_name='__main__')
