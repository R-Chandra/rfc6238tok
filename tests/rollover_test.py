#!/usr/bin/python3
"""
Checks code rollovers in real time: no fake clock.

Runs rfc6238tok's real window (its own after() loop and the real clock
drive everything) and watches it every 0.1 s until two real rollovers
have happened.  Checks:
  - each rollover is first seen 0 to 0.2 s after the expected moment
    (the step boundary, or 0.75 s before it with --anticipate), and the
    measured offset is printed
  - at every other sample both codes equal codes computed here, with
    this script's own HMAC, for the current and the next step
  - the old next code becomes the current code
  - the progress bar's value and color (yellow 10 s or less left, red
    5 s or less) match the time left as of the program's last tick
  - the next code's copy button, pressed about 5 s before the second
    rollover: until the rollover the selection serves the next row; at
    the rollover the selection and highlight move to the current row
    and the selection gives the copied code

Three scenarios run at the same time, each in its own process and
window: 30 s default timing, 30 s with --anticipate, and an otpauth URI
with 8 digits, SHA256 and a 60 s period with --anticipate.  Takes about
2 minutes.  Uses only the RFC 6238 test secret.  Needs an X display;
replaces whatever is on your clipboard and in your selection.

Usage: tests/rollover_test.py [--script path]
       tests/rollover_test.py [--script path] --scenario NAME   (one only)
"""

import base64
import builtins
import hashlib
import hmac
import math
import os
import struct
import subprocess
import sys
import time

SECRET = 'GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ'
SCENARIOS = {
    # name: (seed line, extra arguments, period, digits, algorithm, lead)
    '30s': (SECRET, [], 30, 6, 'sha1', 0),
    '30s-anticipate': (SECRET, ['--anticipate'], 30, 6, 'sha1', 0.75),
    '60s-otpauth-anticipate': (
        'otpauth://totp/T?secret=' + SECRET +
        '&digits=8&period=60&algorithm=SHA256',
        ['--anticipate'], 60, 8, 'sha256', 0.75),
}
SAMPLE_MS = 100     # the user's choice of precision
WINDOW = 0.2        # allowed delay between expected and first seen rollover

args = sys.argv[1:]
script = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      '..', 'rfc6238tok')
if args[:1] == ['--script']:
    script = os.path.abspath(args[1])
    args = args[2:]


def run_all():
    """start one process per scenario, wait for all, report"""
    procs = {}
    for name in SCENARIOS:
        procs[name] = subprocess.Popen(
            [sys.executable, '-I', os.path.abspath(__file__),
             '--script', script, '--scenario', name])
    failed = [name for name, p in procs.items() if p.wait() != 0]
    if failed:
        print('FAILURES in: ' + ', '.join(failed))
        sys.exit(1)
    print('ALL OK')


def run_one(name):
    seedline, extra, period, digits, algo, lead = SCENARIOS[name]
    key = base64.b32decode(SECRET)
    failures = []

    def say(msg):
        print('[%s] %s' % (name, msg))
        sys.stdout.flush()

    def check(msg, cond):
        if not cond:
            failures.append(msg)
            # a broken check fails at every sample: show the first few
            if len(failures) <= 10:
                say('FAIL ' + msg)
            elif len(failures) == 11:
                say('(further failures not shown)')
        return cond

    def ref_code(t, off):
        """independent TOTP for time t (with lead), step offset off"""
        step = math.floor((t + lead) / period) + off
        mac = hmac.new(key, struct.pack('>Q', step),
                       getattr(hashlib, algo)).digest()
        o = mac[-1] & 0x0f
        val = struct.unpack('>I', mac[o:o + 4])[0] & 0x7fffffff
        return str(val % 10 ** digits).zfill(digits)

    def expected_moment(t):
        """the latest rollover moment at or before t"""
        return math.floor((t + lead) / period) * period - lead

    state = {'prev_tok': None, 'prev_next': None, 'rollovers': 0,
             'copied': None, 'pressed': False, 'start': time.time(),
             'last_progress': 0}

    def observe():
        root = ns['root']
        t = time.time()
        tok = ns['tok']['text']
        nxt = ns['nextTok']['text']
        style = str(ns['countDownTimer']['style'])
        value = float(ns['countDownTimer']['value'])
        e = expected_moment(t)
        secsleft = period - ((t + lead) % period)
        # time since the program's last tick (whole effective second)
        since_tick = (t + lead) % 1

        if state['prev_tok'] is not None and tok != state['prev_tok']:
            state['rollovers'] += 1
            offset = t - e
            say('rollover %d seen %.3f s after the expected moment'
                % (state['rollovers'], offset))
            check('rollover %d once and on time (offset %.3f s, allowed '
                  '0 to %.1f)' % (state['rollovers'], offset, WINDOW),
                  0 <= offset <= WINDOW)
            check('rollover %d: old next code became the current code'
                  % state['rollovers'], tok == state['prev_next'])
            if state['copied'] is not None:
                check('after rollover: currOrNext is curr',
                      ns['currOrNext'] == 'curr')
                # the color can be yellow: the scenarios run at the same
                # time, and another test window may have taken the
                # selection.  What matters is that the highlight moved
                # and kept its color.
                check('after rollover: highlight moved to the current row '
                      '(%s)' % state['litcolor'],
                      ns['cp'].cget('background') == state['litcolor'] and
                      ns['nextCp'].cget('background') ==
                      ns['btnDefaultBg'])
                # what this window serves for a paste; asking X could
                # reach another test window that owns the selection
                sel = ns['retn_sel_str']('0', '4000')
                check('after rollover: selection gives the copied code '
                      '(%s), now current' % state['copied'],
                      sel == state['copied'] == tok)
                state['copied'] = None
        elif t - e > WINDOW:
            # outside the rollover window the codes must be exact
            check('at %.2f s: current code %s, expected %s'
                  % (t, tok, ref_code(t, 0)), tok == ref_code(t, 0))
            check('at %.2f s: next code %s, expected %s'
                  % (t, nxt, ref_code(t, 1)), nxt == ref_code(t, 1))

        # at startup the program sets the bar from the exact time left;
        # from its first whole-second tick on, from the time at the tick
        if since_tick > WINDOW and t - state['start'] > 1 + WINDOW:
            # as of the program's last tick, ceil(secsleft) - 0.005 s
            # were left
            atick = math.ceil(secsleft) - 0.005
            if atick <= 5:
                want = 'red'
            elif atick <= 10:
                want = 'yel'
            else:
                want = 'grn'
            check('at %.2f s: bar color %s, expected %s'
                  % (t, style, want), style.startswith(want + '.'))
            check('at %.2f s: bar value %.2f, expected about %.2f'
                  % (t, value, atick), abs(value - atick) < 0.1)

        if state['copied'] is not None:
            check('before rollover: currOrNext is next',
                  ns['currOrNext'] == 'next')
            check('before rollover: selection gives the next code',
                  ns['retn_sel_str']('0', '4000') == nxt)
            state['litcolor'] = ns['nextCp'].cget('background')

        # press the next row's copy button about 5 s before rollover 2
        if (state['rollovers'] == 1 and not state['pressed']
                and 4.5 < secsleft <= 5.0):
            ns['nextCp'].invoke()
            state['pressed'] = True
            state['copied'] = ns['nextTok']['text']
            say('pressed the next code copy button (%s), %.1f s before '
                'the rollover' % (state['copied'], secsleft))

        if t - state['last_progress'] >= 10:
            state['last_progress'] = t
            say('waiting: %d rollover(s) seen, next in %.1f s'
                % (state['rollovers'], secsleft))

        state['prev_tok'], state['prev_next'] = tok, nxt
        if state['rollovers'] >= 2:
            check('two rollovers seen', True)
            root.after(500, root.destroy)
        elif t - state['start'] > 2 * period + 15:
            check('two rollovers within %d s' % (2 * period + 15), False)
            root.destroy()
        else:
            root.after(SAMPLE_MS, observe)

    def hook():
        ns['root'].after(SAMPLE_MS, observe)
        ns['root'].mainloop()

    src = open(script).read()
    assert src.count('root.mainloop()') == 1
    src = src.replace('root.mainloop()', 'TEST_HOOK()')
    sys.argv = [script] + extra + ['Test ' + name]
    ns = {'__name__': '__main__', 'TEST_HOOK': hook}
    builtins.input = lambda prompt='': seedline
    say('started; period %d s, lead %.2f s' % (period, lead))
    exec(compile(src, script, 'exec'), ns)

    if failures:
        say('%d check(s) FAILED' % len(failures))
        sys.exit(1)
    say('OK')


if args[:1] == ['--scenario']:
    run_one(args[1])
else:
    run_all()
