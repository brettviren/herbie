"""A uniform "completions" command for Click command line programs."""

from __future__ import annotations

import os
from pathlib import Path

import click
from click.shell_completion import get_completion_class

SHELLS = [s for s in ("bash", "zsh", "fish", "powershell") if get_completion_class(s)]


def current_shell() -> str | None:
    """Guess the shell running this program: the parent process, else $SHELL."""
    names = []
    try:
        names.append(Path(f"/proc/{os.getppid()}/comm").read_text().strip())
    except OSError:
        pass
    names.append(Path(os.environ.get("SHELL", "")).name)
    for name in names:
        name = name.lstrip("-")  # login shells show as "-bash"
        if name in ("pwsh", "powershell"):
            name = "powershell"
        if name in SHELLS:
            return name
    return None


def completion_install_path(prog: str, shell: str) -> Path | None:
    """The per-user file a shell loads completions from, if a convention is known."""
    home = Path.home()
    data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share")
    conf = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    if shell == "bash":  # bash-completion >= 2.0 loads these on demand
        return data / "bash-completion" / "completions" / prog
    if shell == "fish":
        return conf / "fish" / "completions" / f"{prog}.fish"
    return None


def completion_source(cli: click.Command, prog: str, shell: str) -> str:
    """The code that SHELL evaluates to complete PROG."""
    cls = get_completion_class(shell)
    complete_var = f"_{prog.upper().replace('-', '_')}_COMPLETE"
    return cls(cli, {}, prog, complete_var).source()


def add_completions(cli: click.Group, prog: str) -> click.Command:
    """Add the "completions" command to the top level group of program PROG."""

    @cli.command("completions", help=f"""Generate shell completion code for {prog}.

    \b
      {prog} completions -i              # bash: ~/.local/share/bash-completion/completions/{prog}
      {' ' * len(prog)}                             # fish: ~/.config/fish/completions/{prog}.fish
      {prog} completions -s zsh -o ~/.zfunc/_{prog}   # then: fpath+=~/.zfunc in .zshrc
      eval "$({prog} completions -s bash)"
    """)
    @click.option("-s", "--shell", type=click.Choice(SHELLS),
                  help="Target shell (default: the current shell).")
    @click.option("-o", "--output", type=click.Path(dir_okay=False, path_type=Path),
                  help="Write to this file instead of stdout.")
    @click.option("-i", "--install", is_flag=True,
                  help="Write to the shell's per-user completion directory.")
    @click.option("-f", "--force", is_flag=True, help="Overwrite an existing file.")
    def completions(shell, output, install, force):
        if output and install:
            raise click.UsageError("use only one of --output and --install")
        if not shell:
            shell = current_shell()
            if not shell:
                raise click.UsageError(f"cannot tell the current shell; give --shell ({', '.join(SHELLS)})")
        if install:
            output = completion_install_path(prog, shell)
            if output is None:
                raise click.ClickException(
                    f"no known default completion location for {shell}; use --output")
        source = completion_source(cli, prog, shell)
        if not source.endswith("\n"):
            source += "\n"
        if output is None:
            click.echo(source, nl=False)
            return
        if output.exists() and not force:
            raise click.ClickException(f"{output} exists (use --force to overwrite)")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(source)
        if install:
            click.echo(output)

    return completions
