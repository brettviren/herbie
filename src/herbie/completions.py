"""A uniform "completions" command for Click command line programs.

The code it generates asks the program itself what can come next, each time.  So
a program completes on its own data by giving parameters a ``shell_complete``.
This also mends how Click passes such values through each shell.
"""

from __future__ import annotations

import os
from pathlib import Path

import click
from click.shell_completion import (
    BashComplete,
    CompletionItem,
    FishComplete,
    ZshComplete,
    add_completion_class,
    get_completion_class,
    split_arg_string,
)

SHELLS = [s for s in ("bash", "zsh", "fish", "powershell") if get_completion_class(s)]


@add_completion_class
class Bash(BashComplete):
    """Bash splits words at ":" and "=" too, and only replaces the last piece.

    So this joins the pieces for the program, and takes what is before the last
    one off the program's answers.
    """

    source_template = r"""%(complete_func)s() {
    local IFS=$'\n'
    local response type value space piece prefix="" rest=$COMP_LINE
    local -a words=()
    local i n=-1

    for ((i = 0; i <= COMP_CWORD; i++)); do
        piece=${COMP_WORDS[i]}
        space=${rest%%%%[![:space:]]*}
        if [[ $i == 0 || -n $space ]]; then
            n=$((n + 1))
            words[n]=""
        fi
        rest=${rest#"$space"}
        rest=${rest#"$piece"}
        prefix=${words[n]}
        words[n]+=$piece
        [[ $piece == [:=]* ]] && prefix=${words[n]}
    done

    response=$(env COMP_WORDS="${words[*]}" COMP_CWORD=$n %(complete_var)s=bash_complete $1)

    while IFS=',' read -r type value; do
        if [[ $type == 'dir' ]]; then
            COMPREPLY=()
            compopt -o dirnames
        elif [[ $type == 'file' ]]; then
            COMPREPLY=()
            compopt -o default
        elif [[ $type == 'plain' ]]; then
            COMPREPLY+=("${value#"$prefix"}")
        fi
    done <<< "$response"

    return 0
}

complete -o nosort -F %(complete_func)s %(prog_name)s
"""


@add_completion_class
class Zsh(ZshComplete):
    def format_completion(self, item: CompletionItem) -> str:
        if item.help and ":" in item.value:  # the zsh code takes what is after a ":" as the help
            item = CompletionItem(item.value, item.type)
        return super().format_completion(item)


@add_completion_class
class Fish(FishComplete):
    """Click's fish code cuts a value, or its help, at a ","; this only splits off the type."""

    source_template = """\
function %(complete_func)s;
    set -l response (env %(complete_var)s=fish_complete COMP_WORDS=(commandline -cp) \
COMP_CWORD=(commandline -t) %(prog_name)s);

    for completion in $response;
        set -l metadata (string split -m 1 "," $completion);

        if test $metadata[1] = "dir";
            __fish_complete_directories $metadata[2];
        else if test $metadata[1] = "file";
            __fish_complete_path $metadata[2];
        else if test $metadata[1] = "plain";
            echo $metadata[2];
        end;
    end;
end;

complete --no-files --command %(prog_name)s --arguments \
"(%(complete_func)s)";
"""

    def get_completion_args(self) -> tuple[list[str], str]:
        args, incomplete = super().get_completion_args()
        if incomplete[:1] in ("'", '"'):  # fish gives an open quote as typed
            incomplete = "".join(split_arg_string(incomplete)[:1])
            if incomplete and args and args[-1] == incomplete:
                args.pop()
        return args, incomplete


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
