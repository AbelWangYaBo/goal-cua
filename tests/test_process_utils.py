import subprocess
import sys

import pytest

from goalcua.process_utils import run_process_tree


def test_run_process_tree_times_out():
    with pytest.raises(subprocess.TimeoutExpired):
        run_process_tree([sys.executable, "-c", "import time; time.sleep(5)"], timeout=0.2)


def test_run_process_tree_returns_output():
    result = run_process_tree([sys.executable, "-c", "print('ok')"], timeout=5)
    assert result.returncode == 0
    assert result.stdout.strip() == "ok"
