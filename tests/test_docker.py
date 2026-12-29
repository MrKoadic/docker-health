import json
import subprocess
import sys
from unittest.mock import patch

import pytest

from docker_health.cli import main
from docker_health.snapshot import DockerError, collect, format_table


def runner(args, **kwargs):
    assert kwargs["timeout"] == 10
    assert "shell" not in kwargs
    if "ps" in args:
        return subprocess.CompletedProcess(args, 0, "abc\ndef\n", "")
    if "inspect" in args:
        return subprocess.CompletedProcess(
            args,
            0,
            json.dumps(
                [
                    {
                        "Id": "abc",
                        "Name": "/web",
                        "State": {"Status": "running", "Health": {"Status": "unhealthy"}},
                    },
                    {"Id": "def", "Name": "/db", "State": {"Status": "exited"}},
                ]
            ),
            "",
        )
    return subprocess.CompletedProcess(
        args,
        0,
        json.dumps({"ID": "abc", "CPUPerc": "1.5%", "MemUsage": "10MiB / 1GiB", "MemPerc": "1%"}),
        "",
    )


def test_collect():
    with patch("docker_health.snapshot.subprocess.run", side_effect=runner):
        rows = collect()
    assert rows[0].health == "unhealthy"
    assert rows[0].cpu_percent == 1.5
    assert rows[1].cpu_percent is None
    assert rows[1].health == "not configured"
    assert "unhealthy" in format_table(rows)
    assert "N/A" in format_table(rows)


def test_empty():
    with patch(
        "docker_health.snapshot.subprocess.run",
        return_value=subprocess.CompletedProcess([], 0, "", ""),
    ):
        assert collect() == ()
    assert format_table(()) == "No containers found."


@pytest.mark.parametrize(
    "failure",
    [
        FileNotFoundError(),
        subprocess.TimeoutExpired("docker", 10),
        subprocess.CalledProcessError(1, "docker", stderr="secret"),
    ],
)
def test_command_errors(failure):
    with patch("docker_health.snapshot.subprocess.run", side_effect=failure):
        with pytest.raises(DockerError):
            collect()


def test_failed_result():
    with patch(
        "docker_health.snapshot.subprocess.run",
        return_value=subprocess.CompletedProcess([], 1, "", "secret"),
    ):
        with pytest.raises(DockerError, match="Docker command failed"):
            collect()


def test_bad_json():
    def bad(args, **kwargs):
        result = runner(args, **kwargs)
        return subprocess.CompletedProcess(
            args, 0, "broken" if "inspect" in args else result.stdout
        )

    with patch("docker_health.snapshot.subprocess.run", side_effect=bad):
        with pytest.raises(DockerError, match="Invalid Docker response"):
            collect()


def test_main(capsys):
    with patch("docker_health.snapshot.subprocess.run", side_effect=runner):
        assert main(["--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["containers"][0]["name"] == "web"
    with patch("docker_health.cli.collect", side_effect=DockerError("unavailable")):
        assert main([]) == 1
    assert "unavailable" in capsys.readouterr().err
    assert main(["--interval", "0"]) == 2


def test_watch(capsys):
    with (
        patch("docker_health.cli.collect", side_effect=[(), KeyboardInterrupt()]),
        patch("docker_health.cli.time.sleep"),
    ):
        assert main(["--watch"]) == 0
    assert "No containers" in capsys.readouterr().out


def test_cli_help():
    result = subprocess.run(
        [sys.executable, "-m", "docker_health", "--help"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0
    assert "--watch" in result.stdout
