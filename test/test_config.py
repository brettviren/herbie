#!/usr/bin/env pytest
'''
Test loading of the configuration file.
'''
import click
from click.testing import CliRunner

from herbie.__main__ import cli


def test_config_option(tmp_path):
    'The file given by --config is the one loaded.'
    cfg = tmp_path / 'my.cfg'
    cfg.write_text('[tasks]\nmytask = (clients)\n')

    tasks = []

    @click.command('show-tasks')
    @click.pass_context
    def show_tasks(ctx):
        tasks.extend(ctx.obj.cfg['tasks'])

    cli.add_command(show_tasks)
    try:
        got = CliRunner().invoke(cli, ['--config', str(cfg), 'show-tasks'],
                                 catch_exceptions=False)
    finally:
        del cli.commands['show-tasks']
    assert got.exit_code == 0
    assert tasks == ['mytask']
