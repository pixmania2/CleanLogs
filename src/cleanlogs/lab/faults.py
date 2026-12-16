"""Applies and undoes faults. The services contain no code that knows about them."""

import os
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

from cleanlogs.lab.scenario import (
    ROOT,
    CpuLimit,
    DroppedIndex,
    NetworkFault,
    Outage,
    Release,
    Scenario,
    TableLock,
)
from cleanlogs.lab.stack import compose, postgres, run, toxiproxy, wait_until_healthy

CANDIDATE = "cleanlogs-candidate"
UPSTREAM_PORTS = {"payment": 8080, "restaurant": 8000}
HISTORY_INDEX = "orders.orders_by_customer"
OLD_ORDERS = 2_000_000
LOCK_SECONDS = 600


def seed_old_orders() -> None:
    """Give the orders table enough rows for an index to matter."""
    if int(postgres("SELECT count(*) FROM orders.orders")) >= OLD_ORDERS:
        return
    postgres(
        "INSERT INTO orders.orders"
        " SELECT gen_random_uuid(), 'customer-' || n % 10000, 'noodle-bar', 1350, 'DELIVERED',"
        " now() - interval '1 day' - n * interval '10 seconds'"
        f" FROM generate_series(1, {OLD_ORDERS}) AS n"
    )
    postgres("VACUUM ANALYZE orders.orders")


def image_of(release: Release) -> str:
    return f"cleanlogs-lab-{release.patch}" if release.patch else f"cleanlogs-{release.service}"


def build_release(release: Release) -> None:
    """Build the patched service, leaving the working copy untouched."""
    if not release.patch:
        return
    patch = ROOT / "faultlab" / "releases" / f"{release.patch}.patch"
    with tempfile.TemporaryDirectory() as folder:
        for name in ("src", "java"):
            ignore = shutil.ignore_patterns("target", "__pycache__")
            shutil.copytree(ROOT / name, Path(folder, name), ignore=ignore)
        for name in ("Dockerfile", ".dockerignore", "pyproject.toml", "uv.lock", "README.md"):
            shutil.copy(ROOT / name, folder)
        run("git", "-C", folder, "apply", str(patch))
        context = Path(folder, "java") if release.service == "payment" else Path(folder)
        argument = f"SERVICE={release.service}"
        image = image_of(release)
        run("docker", "build", "--quiet", "--tag", image, "--build-arg", argument, str(context))


def start_candidate(release: Release) -> None:
    """Start the new version beside the old one, and wait until it can take traffic."""
    with tempfile.TemporaryDirectory() as folder:
        override = Path(folder, "release.yaml")
        override.write_text(f"services: {{{release.service}: {{image: {image_of(release)}}}}}")
        settings = [f"--env={name}={value}" for name, value in release.settings.items()]
        compose(
            *("--file", "compose.yaml", "--file", str(override)),
            *("run", "--detach", "--no-deps", "--name", CANDIDATE, *settings, release.service),
        )
    wait_until_healthy(CANDIDATE)


def remove_candidate() -> None:
    with suppress(RuntimeError):
        run("docker", "rm", "--force", CANDIDATE)


def send_traffic_to(service: str, host: str) -> None:
    if service in UPSTREAM_PORTS:
        toxiproxy("POST", f"/proxies/{service}", {"upstream": f"{host}:{UPSTREAM_PORTS[service]}"})


def release_lock() -> None:
    postgres(
        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
        " WHERE pid <> pg_backend_pid() AND query LIKE '%pg_sleep%'"
    )


def apply(scenario: Scenario) -> None:
    """Start the fault. A release must already have its candidate running."""
    match scenario.action:
        case NetworkFault() as fault:
            toxic = {"name": "fault", "type": fault.toxic, "attributes": fault.attributes}
            toxiproxy("POST", f"/proxies/{fault.proxy}/toxics", toxic)
        case Outage() as fault:
            toxiproxy("POST", f"/proxies/{fault.proxy}", {"enabled": False})
        case Release() as release:
            send_traffic_to(release.service, CANDIDATE)
            compose("stop", release.service)
        case DroppedIndex():
            postgres(f"DROP INDEX {HISTORY_INDEX}")
        case TableLock() as fault:
            lock = f"BEGIN; LOCK TABLE {fault.table}; SELECT pg_sleep({LOCK_SECONDS})"
            compose("exec", "-d", "postgres", "psql", "-U", "cleanlogs", "-c", lock)
        case CpuLimit() as fault:
            container = compose("ps", "--quiet", fault.service)
            run("docker", "update", "--cpus", str(fault.cpus), container)


def undo(scenario: Scenario) -> None:
    match scenario.action:
        case NetworkFault():
            toxiproxy("POST", "/reset")
        case Outage() as fault:
            toxiproxy("POST", f"/proxies/{fault.proxy}", {"enabled": True})
        case Release() as release:
            compose("up", "--detach", "--wait", "--no-deps", release.service)
            send_traffic_to(release.service, release.service)
            remove_candidate()
        case DroppedIndex():
            postgres(
                "CREATE INDEX IF NOT EXISTS orders_by_customer"
                " ON orders.orders (customer_id, created_at DESC)"
            )
        case TableLock():
            release_lock()
        case CpuLimit() as fault:
            container = compose("ps", "--quiet", fault.service)
            run("docker", "update", "--cpus", str(os.cpu_count()), container)


@contextmanager
def prepared(scenario: Scenario) -> Iterator[None]:
    """Get everything ready, and always put the stack back afterwards."""
    remove_candidate()
    try:
        if isinstance(scenario.action, Release):
            build_release(scenario.action)
            start_candidate(scenario.action)
        yield
    finally:
        undo(scenario)
