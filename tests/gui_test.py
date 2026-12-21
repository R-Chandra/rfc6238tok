#!/usr/bin/python3
"""
Runs rfc6238tok's real window with the RFC 6238 test secret and presses
its copy buttons from this script.

Checks what each button puts on the clipboard and in the selection, the
button highlight colors, the yellow highlight after a lost selection,
and the switch to the current row at rollover (the clock is faked to
jump past a rollover).

Needs an X display.  It opens a window for a few seconds and replaces
whatever is on your clipboard and in your selection.

Usage: tests/gui_test.py [path-to-rfc6238tok]
"""

import builtins
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True     # no __pycache__ in tests/
import testnotice

script = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', 'rfc6238tok')

src = open(script).read()
assert src.count('root.mainloop()') == 1
src = src.replace('root.mainloop()', 'TEST_HOOK()')

results = []

def check(name, cond):
    results.append(cond)
    print(('PASS ' if cond else 'FAIL ') + name)

def hook():
    root = ns['root']; cp = ns['cp']; nxt = ns['nextCp']
    tok = ns['tok']; nextTok = ns['nextTok']
    root.update()
    dflt = ns['btnDefaultBg']

    def scenario(lose):
        copied = nextTok['text']
        nxt.invoke(); root.update()
        check('clipboard = next code', root.clipboard_get() == copied)
        check('selection = next code', root.selection_get() == copied)
        check('next button green', nxt.cget('background') == 'green'
              and nxt.cget('activebackground') == 'green')
        check('curr button default', cp.cget('background') == dflt)
        if lose:
            ns['lostsel']()
            check('lostsel -> next button yellow',
                  nxt.cget('background') == 'yellow')
        # jump to just after the next rollover
        fake = types.SimpleNamespace()
        base = (ns['shownStep'] + 1) * 30 + 0.2
        fake.time = lambda: base
        ns['time'] = fake
        ns['upd'](ns['seed'])
        root.update()
        want = 'yellow' if lose else 'green'
        check('rollover: currOrNext is curr', ns['currOrNext'] == 'curr')
        check('rollover: copied code now current', tok['text'] == copied)
        check('rollover: selection = copied code',
              root.selection_get() == copied)
        check('rollover: curr button ' + want,
              cp.cget('background') == want)
        check('rollover: next button default',
              nxt.cget('background') == dflt)

    scenario(False)
    scenario(True)
    cp.invoke(); root.update()
    check('curr copy: selection = current',
          root.selection_get() == tok['text'])
    check('curr copy: curr green, next default',
          cp.cget('background') == 'green'
          and nxt.cget('background') == dflt)
    root.after(1500, root.destroy)
    root.mainloop()

testnotice.warn_and_wait('gui_test.py', 'about 5 seconds')
notice = testnotice.start_notice('gui_test.py', 5)
sys.argv = [script, 'Test']
ns = {'__name__': '__main__', 'TEST_HOOK': hook}
builtins.input = lambda prompt='': 'GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ'
try:
    exec(compile(src, script, 'exec'), ns)
except KeyboardInterrupt:
    print('\nAborted with Ctrl-C.')
    results.append(False)
finally:
    testnotice.stop_notice(notice)
ok = bool(results) and all(results)
print('ALL OK' if ok else 'FAILURES')
testnotice.finished(ok)
sys.exit(0 if ok else 1)
