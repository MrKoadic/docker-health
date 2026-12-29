import json
import math
import subprocess
from dataclasses import dataclass


class DockerError(RuntimeError):
    pass


@dataclass(frozen=True)
class Container:
    id: str
    name: str
    state: str
    health: str
    cpu_percent: float | None
    memory_usage: str | None
    memory_percent: float | None


def _command(*args: str) -> str:
    try:
        result = subprocess.run(
            ["docker", *args], capture_output=True, text=True, timeout=10, check=True
        )
        if result.returncode:
            raise DockerError("Docker command failed; check daemon access and Docker context")
        return result.stdout
    except FileNotFoundError as exc:
        raise DockerError("Docker CLI was not found on PATH") from exc
    except subprocess.TimeoutExpired as exc:
        raise DockerError("Docker command timed out after 10 seconds") from exc
    except subprocess.CalledProcessError as exc:
        raise DockerError("Docker command failed; check daemon access and Docker context") from exc
    except OSError as exc:
        raise DockerError("Unable to execute Docker CLI") from exc


def _percent(value: str | None) -> float | None:
    if not value or value == "--":
        return None
    parsed = float(value.rstrip("%"))
    if not math.isfinite(parsed) or parsed < 0:
        raise ValueError("Invalid percentage")
    return parsed


def collect() -> tuple[Container, ...]:
    ids = tuple(
        line.strip()
        for line in _command("ps", "--all", "--quiet", "--no-trunc").splitlines()
        if line.strip()
    )
    if not ids:
        return ()
    try:
        inspected = json.loads(_command("inspect", *ids))
        stats_text = _command("stats", "--no-stream", "--no-trunc", "--format", "{{json .}}", *ids)
        stats = {
            row["ID"]: row
            for row in (json.loads(line) for line in stats_text.splitlines() if line.strip())
        }
        return tuple(_container(item, stats.get(item["Id"])) for item in inspected)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise DockerError("Invalid Docker response") from exc


def _container(item: dict, resource: dict | None) -> Container:
    state = item["State"]
    running = state["Status"] == "running"
    resource = resource if running and resource is not None else {}
    return Container(
        item["Id"],
        item["Name"].lstrip("/"),
        state["Status"],
        state.get("Health", {}).get("Status", "not configured"),
        _percent(resource.get("CPUPerc")),
        resource.get("MemUsage"),
        _percent(resource.get("MemPerc")),
    )


def _safe(value: str) -> str:
    return "".join(char if char.isprintable() else "?" for char in value)


def format_table(rows: tuple[Container, ...]) -> str:
    if not rows:
        return "No containers found."
    headers = ("NAME", "STATE", "HEALTH", "CPU", "MEMORY", "MEM %")
    values = tuple(
        (
            _safe(row.name),
            _safe(row.state),
            _safe(row.health),
            f"{row.cpu_percent:.2f}%" if row.cpu_percent is not None else "N/A",
            _safe(row.memory_usage) if row.memory_usage else "N/A",
            f"{row.memory_percent:.2f}%" if row.memory_percent is not None else "N/A",
        )
        for row in rows
    )
    widths = tuple(
        max(len(record[index]) for record in (headers, *values)) for index in range(len(headers))
    )
    return "\n".join(
        "  ".join(value.ljust(widths[index]) for index, value in enumerate(record))
        for record in (headers, *values)
    )
