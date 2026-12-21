#!/usr/bin/python3
"""
Checks rfc6238tok's token and selection logic without opening a window.

Pulls calc_tok() and retn_sel_str() out of the script, runs calc_tok()
at fixed times against the RFC 6238 Appendix B SHA1 test vectors (last
6 digits), checks that the next code equals the current code 30 s
later, checks the selection slicing, and checks the base32 padding.

Usage: tests/check_logic.py [path-to-rfc6238tok]
"""

import ast
import base64
import hashlib
import hmac
import os
import struct
import sys
import types

script = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', 'rfc6238tok')

tree = ast.parse(open(script).read())
funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef)
         and n.name in ('calc_tok', 'retn_sel_str')]
fake_time = types.SimpleNamespace(now=0)
fake_time.time = lambda: fake_time.now
ns = {'hmac': hmac, 'hashlib': hashlib, 'struct': struct, 'time': fake_time}
exec(compile(ast.Module(body=funcs, type_ignores=[]), script, 'exec'), ns)

ok = True

def check(name, cond):
    global ok
    ok &= cond
    print(('PASS ' if cond else 'FAIL ') + name)

key = b'12345678901234567890'
vectors = {59: '287082', 1111111109: '081804', 1111111111: '050471',
           1234567890: '005924', 2000000000: '279037'}
for t, want in vectors.items():
    fake_time.now = t
    got = ns['calc_tok'](key)
    check('calc_tok at %d: %s (want %s)' % (t, got, want), got == want)

for t in vectors:
    fake_time.now = t
    nxt = ns['calc_tok'](key, 1)
    fake_time.now = t + 30
    cur = ns['calc_tok'](key)
    check('next code at %d equals code 30 s later' % t, nxt == cur)

ns.update(tok={'text': '123456'}, nextTok={'text': '654321'},
          currOrNext='curr')
for off, n, want in [(0, 4000, '123456'), (2, 3, '345'),
                     (4, 4000, '56'), (6, 10, '')]:
    got = ns['retn_sel_str'](str(off), str(n))
    check('selection offset %d max %d: %r' % (off, n, got), got == want)
ns['currOrNext'] = 'next'
check('selection follows next row',
      ns['retn_sel_str']('0', '4000') == '654321')

for n in range(8):
    p = (8 - n % 8) % 8
    check('padding for length %d adds %d' % (n, p), (n + p) % 8 == 0)
s = 'JBSWY3DPEHPK3PXPJBSWY3DPEH'
check('unpadded 26 character seed decodes',
      base64.b32decode(s + '=' * ((8 - len(s) % 8) % 8)) ==
      b'Hello!\xde\xad\xbe\xefHello!')

print('ALL OK' if ok else 'FAILURES')
sys.exit(0 if ok else 1)
