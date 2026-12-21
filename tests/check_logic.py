#!/usr/bin/python3
"""
Checks rfc6238tok's token and selection logic without opening a window.

Pulls calc_tok(), retn_sel_str(), normalize_b32() and parse_seed_line()
out of the script.  Runs calc_tok() at fixed times against the RFC 6238
Appendix B test vectors (SHA1, SHA256 and SHA512, 8 digits, plus the
default 6 digit SHA1), checks that the next code equals the code one
period later (30 s and 60 s periods), checks the selection slicing, the
base32 normalizing, and the parsing of otpauth:// URIs and the other
stdin formats.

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
import urllib.parse

script = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', 'rfc6238tok')

tree = ast.parse(open(script).read())
funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef)
         and n.name in ('calc_tok', 'retn_sel_str', 'normalize_b32',
                        'parse_seed_line')]
fake_time = types.SimpleNamespace(now=0)
fake_time.time = lambda: fake_time.now
ns = {'hmac': hmac, 'hashlib': hashlib, 'struct': struct, 'time': fake_time,
      'urllib': urllib}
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

# RFC 6238 Appendix B, full 8 digit values, with each algorithm's key
rfc_keys = {'SHA1': b'12345678901234567890',
            'SHA256': b'12345678901234567890123456789012',
            'SHA512': b'1234567890123456789012345678901234567890'
                      b'123456789012345678901234'}
rfc_vectors = {
    59:          ('94287082', '46119246', '90693936'),
    1111111109:  ('07081804', '68084774', '25091201'),
    1111111111:  ('14050471', '67062674', '99943326'),
    1234567890:  ('89005924', '91819424', '93441116'),
    2000000000:  ('69279037', '90698825', '38618901'),
    20000000000: ('65353130', '77737706', '47863826'),
}
for t, wants in rfc_vectors.items():
    for algo, want in zip(('SHA1', 'SHA256', 'SHA512'), wants):
        fake_time.now = t
        got = ns['calc_tok'](rfc_keys[algo], digits=8, algorithm=algo)
        check('%s 8 digits at %d: %s (want %s)' % (algo, t, got, want),
              got == want)

# 60 s period: the same code for the whole step, and the next code is
# the code one period later
fake_time.now = 1200            # start of a 60 s step
a = ns['calc_tok'](key, period=60)
fake_time.now = 1259
b = ns['calc_tok'](key, period=60)
nxt = ns['calc_tok'](key, 1, period=60)
fake_time.now = 1260
c = ns['calc_tok'](key, period=60)
check('60 s period: same code from :00 to :59', a == b)
check('60 s period: code changes at the next step', b != c)
check('60 s period: next code equals code 60 s later', nxt == c)

# exact boundary timing, at fake times around a boundary B
B = 1500                        # a multiple of 30
def code_at(t, **kw):
    fake_time.now = t
    return ns['calc_tok'](key, **kw)
old, new = code_at(B - 1), code_at(B + 1)
check('boundary: old and new codes differ', old != new)
check('boundary: 0.01 s before still the old code '
      '(round() switched early)', code_at(B - 0.01) == old)
check('boundary: 0.01 s after is the new code', code_at(B + 0.01) == new)
check('boundary: exactly at B is the new code', code_at(B) == new)
check('lead 0.75: 0.76 s before still the old code',
      code_at(B - 0.76, lead=0.75) == old)
check('lead 0.75: 0.74 s before is the new code',
      code_at(B - 0.74, lead=0.75) == new)
check('lead 0.75: next code 0.74 s before is the code after new',
      code_at(B - 0.74, lead=0.75, stepoffset=1) == code_at(B + 31))
fake_time.now = 0
check('now= overrides the clock', ns['calc_tok'](key, now=B + 0.01) == new)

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

def parsed(line):
    return ns['parse_seed_line'](line)

def rejected(line):
    try:
        ns['parse_seed_line'](line)
    except ValueError as err:
        return str(err)
    return None

seed = 'GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ'
defaults = {'secret': seed, 'period': 30, 'digits': 6, 'algorithm': 'SHA1',
            'label': None}
check('plain seed gets the defaults', parsed(seed) == defaults)
check('plain seed with spaces and lowercase',
      parsed('gezd gnbv gy3t qojq gezd gnbv gy3t qojq') == defaults)
check('JAuth secret= prefix', parsed('secret=' + seed) == defaults)
check('unpadded seed gets padded',
      parsed('JBSWY3DPEHPK3PXPJBSWY3DPEH')['secret'] ==
      'JBSWY3DPEHPK3PXPJBSWY3DPEH======')

full = parsed('otpauth://totp/Example%20Co:alice%40example.com?secret=' +
              seed.lower() + '&issuer=Example&algorithm=sha256&digits=8'
              '&period=60')
check('full otpauth URI', full == {
    'secret': seed, 'period': 60, 'digits': 8, 'algorithm': 'SHA256',
    'label': 'Example Co:alice@example.com'})
check('otpauth URI with only a secret gets the defaults',
      parsed('otpauth://totp/?secret=' + seed) == defaults)
check('otpauth URI with surrounding whitespace',
      parsed('  otpauth://totp/X?secret=' + seed + '\n')['label'] == 'X')

for bad in ['otpauth://hotp/X?secret=' + seed + '&counter=0',
            'otpauth://totp/X?digits=6',
            'otpauth://totp/X?secret=' + seed + '&digits=0',
            'otpauth://totp/X?secret=' + seed + '&digits=six',
            'otpauth://totp/X?secret=' + seed + '&period=-30',
            'otpauth://totp/X?secret=' + seed + '&algorithm=MD5']:
    msg = rejected(bad)
    check('rejected %s: %s' % (bad.split('?')[-1] if 'totp' in bad
                               else 'hotp', msg), msg is not None)

print('ALL OK' if ok else 'FAILURES')
sys.exit(0 if ok else 1)
