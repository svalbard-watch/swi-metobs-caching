"""prepare-config.sh, run for real against a local repository standing in for GitHub."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "prepare-config.sh"
URL = "https://github.com/svalbard-watch/swi-metobs-station-configuration.git"

pytestmark = pytest.mark.skipif(
    os.name == "nt" or not all(shutil.which(tool) for tool in ("bash", "git")),
    reason="needs a POSIX shell with git (run in CI)",
)


def git(cwd, *args):
    identity = ("-c", "user.name=test", "-c", "user.email=test@example.org")
    subprocess.run(["git", *identity, *args], cwd=cwd, check=True, capture_output=True)


class Job:
    """The job's folder, and the repository its configuration comes from."""

    def __init__(self, path):
        self.remote = path / "remote"
        self.work = path / "swi"
        self.copy = path / "copy"
        self.remote.mkdir()
        self.work.mkdir()
        git(self.remote, "init", "-q", "-b", "main")
        # Git reads the GitHub address as the local repository
        self.git_config = path / "gitconfig"
        self.git_config.write_text(f'[url "{self.remote}"]\n\tinsteadOf = {URL}\n')

    def publish(self, text):
        (self.remote / "stations.json").write_text(text)
        git(self.remote, "add", "-A")
        git(self.remote, "commit", "-q", "-m", "change")

    def prepare(self):
        env = {
            **os.environ,
            "GIT_CONFIG_GLOBAL": str(self.git_config),
            "SWI_STATION_CONFIG_COPY": str(self.copy),
        }
        return subprocess.run(
            ["bash", str(SCRIPT)],
            cwd=self.work,
            env=env,
            capture_output=True,
            text=True,
        )

    def read(self):
        files = (self.work / "config" / "stations.json", self.copy / "stations.json")
        return [file.read_text() for file in files]


@pytest.fixture
def job(tmp_path):
    job = Job(tmp_path)
    job.publish("one")
    return job


@pytest.mark.parametrize("mount", [None, "own", "root's"])
def test_clones_first_and_updates_on_the_next_run(job, mount):
    config = job.work / "config"
    if mount:
        config.mkdir()
    if mount == "root's":
        if os.geteuid() != 0:
            pytest.skip("only root can give a folder to another user")
        os.chown(config, 12345, 12345)

    result = job.prepare()
    assert result.returncode == 0, result.stderr
    assert job.read() == ["one", "one"]

    job.publish("two")
    result = job.prepare()
    assert result.returncode == 0, result.stderr
    assert "git pull failed" not in result.stdout, result.stderr
    assert job.read() == ["two", "two"]


def test_keeps_the_configuration_on_disk_when_the_update_fails(job):
    assert job.prepare().returncode == 0
    shutil.rmtree(job.remote)
    result = job.prepare()
    assert result.returncode == 0
    assert "git pull failed" in result.stdout
    assert job.read() == ["one", "one"]


def test_stops_the_run_without_any_configuration(job):
    shutil.rmtree(job.remote)
    assert job.prepare().returncode == 1
