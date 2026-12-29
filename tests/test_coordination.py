import os
import subprocess
import sys
from pathlib import Path

import pytest

from genesis import coordination
from genesis.coordination import exclusive_inference


def test_competing_worktree_and_release(tmp_path, monkeypatch):
    monkeypatch.setattr(coordination, "gettempdir", lambda: str(tmp_path))
    command = [
        sys.executable,
        "-c",
        "from genesis.coordination import exclusive_inference\nwith exclusive_inference(): print('acquired')",
    ]
    env = {
        **os.environ,
        "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
        "TMPDIR": str(tmp_path),
    }

    def contender():
        return subprocess.run(
            command,
            check=False,
            cwd=tmp_path,
            env=env,
            text=True,
            capture_output=True,
            timeout=10,
        )

    with pytest.raises(ValueError, match="interrupted"), exclusive_inference():
        result = contender()
        assert result.returncode != 0 and "Another GENESIS process" in result.stderr
        raise ValueError("interrupted")
    assert contender().stdout.strip() == "acquired"
    with exclusive_inference():
        pass
