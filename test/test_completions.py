import os
import subprocess
import sys

from click.testing import CliRunner

from herbie.__main__ import cli


def test_completions_command(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "conf"))
    # Neither the config, the log file nor the window manager may be touched.
    def no_herbie(*args):
        raise AssertionError("Herbie must not be created")
    monkeypatch.setattr("herbie.__main__.Herbie", no_herbie)
    log = tmp_path / "herbie.log"
    run = CliRunner().invoke

    res = run(cli, ["-l", str(log), "-h", "no-such-herbstclient", "completions", "-s", "bash"])
    assert res.exit_code == 0, res.output
    assert "_HERBIE_COMPLETE=bash_complete" in res.output
    assert not log.exists()

    out = tmp_path / "x" / "_herbie"
    assert run(cli, ["completions", "-s", "zsh", "-o", str(out)]).exit_code == 0
    assert out.read_text().startswith("#compdef herbie")
    res = run(cli, ["completions", "-s", "zsh", "-o", str(out)])
    assert res.exit_code != 0 and "--force" in res.output
    assert run(cli, ["completions", "-s", "zsh", "-o", str(out), "-f"]).exit_code == 0

    res = run(cli, ["completions", "-s", "fish", "-i"])
    path = tmp_path / "conf" / "fish" / "completions" / "herbie.fish"
    assert res.exit_code == 0 and res.output.strip() == str(path)
    assert "fish_complete" in path.read_text()
    assert run(cli, ["completions", "-s", "fish", "-i"]).exit_code != 0

    res = run(cli, ["completions", "-s", "bash", "-i"])
    assert res.output.strip() == str(tmp_path / "data" / "bash-completion" / "completions" / "herbie")
    assert run(cli, ["completions", "-s", "zsh", "-i"]).exit_code != 0
    assert run(cli, ["completions", "-s", "bash", "-i", "-o", str(out)]).exit_code != 0


def complete(*words):
    """What the program's entry point answers to a shell completing the last of WORDS."""
    code = "import sys; sys.argv = ['herbie']; from herbie.__main__ import main; main()"
    env = dict(os.environ, _HERBIE_COMPLETE="bash_complete",
               COMP_WORDS=" ".join(("herbie",) + words), COMP_CWORD=str(len(words)))
    res = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    return res.stdout.splitlines()


def test_completion_works():
    assert complete("comp") == ["plain,completions"]


def test_complete_options():
    assert complete("-L", "") == [f"plain,{n}" for n in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")]
    assert complete("-L", "W") == ["plain,WARNING"]
    assert complete("--log-level", "de") == ["plain,debug"]
    assert complete("-L", "x") == [""]  # an empty line
    assert complete("-l", "he") == ["file,he"]
    assert complete("-c", "he") == ["file,he"]
