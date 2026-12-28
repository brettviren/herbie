#!/usr/bin/env pytest
'''
Test returning focus to the previous window when the focused one closes.
'''
import asyncio

import pytest

import herbie.aherbie as aherbie
from herbie.aherbie import Herbie

OLD, MID, NEW = '0xa', '0xb', '0xc'


class FakeWM:
    '''
    Stand in for herbstluftwm, holding clients as {wid: minimized}.
    '''
    def __init__(self, *wids):
        self.clients = dict.fromkeys(wids, False)
        self.times = list(wids)  # oldest focus first
        self.jumps = []

    async def hc(self, *args):
        words = ' '.join(args).split()
        if 'jumpto' in words:
            self.jumps.append(words[-1])
        elif words[0] == 'get_attr':
            _, wid, attr = words[1].split('.')
            if wid in self.clients:
                return {'winid': wid,
                        'minimized': str(self.clients[wid]).lower()}[attr]
        return ''

    async def window_times(self, tag=None):
        return [(wid, tag, float(num)) for num, wid in enumerate(self.times)
                if wid in self.clients]

    async def focused_tag(self):
        return 'tag'


@pytest.fixture
def wm(monkeypatch):
    wm = FakeWM(OLD, MID, NEW)
    for name in ('hc', 'window_times', 'focused_tag'):
        monkeypatch.setattr(aherbie, name, getattr(wm, name))
    return wm


@pytest.fixture
def make_herbie(tmp_path):
    def make(text=''):
        cfg = tmp_path / 'herbie.cfg'
        cfg.write_text(text)
        return Herbie(cfg)
    return make


def focus(herbie, *wids):
    async def send():
        for wid in wids:
            await herbie.focus_changed('focus_changed', wid)
    asyncio.run(send())


def test_close_refocuses_previous(wm, make_herbie):
    herbie = make_herbie()
    focus(herbie, NEW)
    del wm.clients[NEW]
    focus(herbie, '0x0')
    assert wm.jumps == [MID]


def test_empty_frame_keeps_focus(wm, make_herbie):
    focus(make_herbie(), NEW, '0x0')
    assert wm.jumps == []


def test_close_after_leaving_window(wm, make_herbie):
    'A window closing after focus already left it must not move focus.'
    herbie = make_herbie()
    focus(herbie, NEW, '0x0')
    del wm.clients[NEW]
    focus(herbie, '0x0')
    assert wm.jumps == []


def test_skip_minimized(wm, make_herbie):
    herbie = make_herbie()
    focus(herbie, NEW)
    del wm.clients[NEW]
    wm.clients[MID] = True
    focus(herbie, '0x0')
    assert wm.jumps == [OLD]


def test_close_only_window(wm, make_herbie):
    herbie = make_herbie()
    focus(herbie, NEW)
    wm.clients.clear()
    focus(herbie, '0x0')
    assert wm.jumps == []


def test_unknown_previous_focus(wm, make_herbie):
    focus(make_herbie(), '0x0')
    assert wm.jumps == []


def test_disabled(wm, make_herbie):
    herbie = make_herbie('[focus]\nrefocus_on_close = false\n')
    focus(herbie, NEW)
    del wm.clients[NEW]
    focus(herbie, '0x0')
    assert wm.jumps == []
