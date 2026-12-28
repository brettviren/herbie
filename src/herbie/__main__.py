#!/usr/bin/env python3
'''
A companion to herbstluftwm.
'''
import asyncio
import logging
from pathlib import Path

import click

from herbie.aherbie import Herbie
from herbie.completions import add_completions

log = logging.getLogger("herbie")


def set_logging(log_level="DEBUG", log_file=None):
    log.setLevel(log_level)
    fmt = logging.Formatter('%(asctime)s - %(name)s - '
                            '%(levelname)s - %(message)s')
    if log_file is None:
        hand = logging.StreamHandler()
    else:
        hand = logging.FileHandler(log_file)
    hand.setLevel(log_level)
    hand.setFormatter(fmt)
    log.addHandler(hand)


def complete_log_level(ctx, param, incomplete):
    '''
    The names of log levels, in the case being typed.
    '''
    names = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    if incomplete.islower():
        names = [name.lower() for name in names]
    return [name for name in names if name.startswith(incomplete)]


@click.group()
@click.option("-h", "--hc", default="herbstclient",
              help="Set the herbstclient executable name")
@click.option("-c", "--config",
              type=click.Path(path_type=Path),
              help="Set configuration file")
@click.option("-l", "--log-file", default=None,  # fixme, use XDG
              type=click.Path(),
              help="Set log file, default is terminal")
@click.option("-L", "--log-level", default="INFO",
              shell_complete=complete_log_level,
              help="Set log level")
@click.pass_context
def cli(ctx, hc, log_file, log_level, config):
    if ctx.invoked_subcommand == "completions":
        return  # needs neither config, log file nor window manager
    import herbie.astluft
    herbie.astluft.herbstclient = hc
    set_logging(log_level.upper(), log_file)
    ctx.obj = Herbie(config)


add_completions(cli, "herbie")


@cli.command("version")
def version():
    '''
    Print the version
    '''
    import herbie
    print(herbie.__version__)

@cli.command("hooks")
@click.pass_context
def hooks(ctx):
    '''
    Start herbie loop and respond react to herbstlufwm hooks
    '''
    asyncio.run(ctx.obj.run())


def main():
    cli(obj=None)


if '__main__' == __name__:
    main()
