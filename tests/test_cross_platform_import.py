import subprocess
import sys


def test_framework_imports_without_fcntl():
    code = "import sys; sys.modules['fcntl'] = None; import goalcua.framework; print('ok')"
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok"
