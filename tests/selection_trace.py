#!/usr/bin/python3
"""
Traces who owns the X11 selection (PRIMARY) and the clipboard while
rfc6238tok's copy buttons are pressed from this script.

Runs rfc6238tok's real window with the RFC 6238 test secret, then runs
the given steps in order, 1.5 s apart.  After each step it prints the
label and button colors and the X owners of PRIMARY and CLIPBOARD, and
it prints a stack trace whenever lostsel() is called.  This is how a
clipboard manager taking the selection (for example xfce4-clipman with
"Sync mouse selections" on) was found.

Steps:
  cp       press the current code's copy button
  nextCp   press the next code's copy button
  xsel     have xsel take the selection, as another program would
  exit     close the window, then show who owns PRIMARY afterwards
           (for checking a clipboard manager's "persistent" option);
           must be the last step

Needs an X display, python-xlib, and xsel for the xsel step.  It opens a
window and replaces whatever is in your selection and clipboard.

Usage: tests/selection_trace.py [--script path] [step ...]
Default steps: nextCp cp nextCp xsel
"""

import builtins
import os
import subprocess
import sys
import time
import traceback

from Xlib import display, Xatom

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True     # no __pycache__ in tests/
import testnotice

args = sys.argv[1:]
script = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      '..', 'rfc6238tok')
if args[:1] == ['--script']:
    script = args[1]
    args = args[2:]
steps = args or ['nextCp', 'cp', 'nextCp', 'xsel']
for i, step in enumerate(steps):
    if step not in ('cp', 'nextCp', 'xsel', 'exit'):
        sys.exit('unknown step: ' + step)
    if step == 'exit' and i != len(steps) - 1:
        sys.exit('exit must be the last step')

src = open(script).read()
assert src.count('root.mainloop()') == 1
src = src.replace('root.mainloop()', 'TEST_HOOK()')

d = display.Display()
PRIMARY = Xatom.PRIMARY
CLIPBOARD = d.intern_atom('CLIPBOARD')
xsel_procs = []

def owner_name(atom):
    """the owner's window id, with the WM_CLASS or WM_NAME found on it
    or on its nearest ancestor that has one"""
    w = d.get_selection_owner(atom)
    if not w:
        return 'none'
    name = ''
    win = w
    try:
        for _ in range(10):
            cls = win.get_wm_class()
            if cls:
                name = cls[1]
                break
            wmname = win.get_wm_name()
            if wmname:
                name = wmname
                break
            q = win.query_tree()
            if q.parent == 0 or q.parent == q.root:
                break
            win = q.parent
    except Exception as e:
        name = '?' + type(e).__name__
    return '0x%x %s' % (w.id, name)

def report(label):
    ns['root'].update()
    print('--- %s: label bg=%s cp bg=%s nextCp bg=%s currOrNext=%s' % (
        label, ns['tokenFor'].cget('background'),
        ns['cp'].cget('background'), ns['nextCp'].cget('background'),
        ns['currOrNext']))
    print('    PRIMARY owner:  ', owner_name(PRIMARY))
    print('    CLIPBOARD owner:', owner_name(CLIPBOARD))
    sys.stdout.flush()

def pause(sec):
    end = time.time() + sec
    while time.time() < end:
        ns['root'].update()
        time.sleep(0.02)

def hook():
    real_lostsel = ns['lostsel']

    def traced_lostsel():
        print('>>> lostsel() called from:')
        traceback.print_stack(limit=6)
        sys.stdout.flush()
        real_lostsel()

    ns['lostsel'] = traced_lostsel
    print('our window id: 0x%x' % ns['root'].winfo_id())
    pause(0.5)
    report('start')
    for step in steps:
        print('=== step:', step)
        sys.stdout.flush()
        if step == 'exit':
            break
        if step == 'xsel':
            # -n keeps xsel in the foreground, so it can be stopped at
            # the end instead of serving the selection forever
            p = subprocess.Popen(['xsel', '-n', '-i', '-p'],
                                 stdin=subprocess.PIPE)
            p.stdin.write(b'other text')
            p.stdin.close()
            xsel_procs.append(p)
        else:
            ns[step].invoke()
        report('right after ' + step)
        pause(1.5)
        report('1.5 s after ' + step)
    ns['root'].destroy()

seconds = int(1.5 * len(steps) + 4)
testnotice.warn_and_wait('selection_trace.py ' + ' '.join(steps),
                         'about %d seconds' % seconds)
notice = testnotice.start_notice('selection_trace.py ' + ' '.join(steps),
                                 seconds)
sys.argv = [script, 'Test']
ns = {'__name__': '__main__', 'TEST_HOOK': hook}
builtins.input = lambda prompt='': 'GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ'
try:
    exec(compile(src, script, 'exec'), ns)
    if steps[-1] == 'exit':
        for t in (0.2, 1, 2):
            time.sleep(t)
            print('PRIMARY owner after exit:', owner_name(PRIMARY))
except KeyboardInterrupt:
    print('\nAborted with Ctrl-C.')
finally:
    for p in xsel_procs:
        p.terminate()
        p.wait()
    testnotice.stop_notice(notice)
testnotice.finished()
