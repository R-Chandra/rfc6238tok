# tests

Test scripts for rfc6238tok.  Each one finds `../rfc6238tok` by itself, so it
can be run from any directory.  They all use the RFC 6238 test secret
(`GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ`, the ASCII string "12345678901234567890"),
never a real seed.

- `check_logic.py`: no window.  Checks the codes against the RFC 6238 test
  vectors (SHA1, SHA256 and SHA512), the next code with 30 and 60 second
  periods, the selection slicing, the base32 padding, and the parsing of
  otpauth URIs and the other stdin formats.
- `gui_test.py`: opens the real window for a few seconds and presses the copy
  buttons from the script.  Checks the clipboard, the selection, the button
  colors and what happens at rollover.
- `selection_trace.py`: opens the real window, runs the steps you give it
  (`cp`, `nextCp`, `xsel`, `exit`), and prints who owns the selection and the
  clipboard after each one.  Use it to see whether a clipboard manager takes
  the selection.  Needs python-xlib, and xsel for the `xsel` step.
- `rollover_test.py`: real time, no fake clock.  Runs three real windows at
  once (30 s, 30 s with `--anticipate`, and an 8 digit SHA256 otpauth URI with
  a 60 s period and `--anticipate`) and watches each every 0.1 s through two
  real rollovers.  Checks that each rollover comes within 0.2 s after the
  expected moment (and prints how far after), that the codes are right at
  every other sample, the progress bar, and the switch to the current row
  after copying the next code.  Takes about 2 minutes.

`gui_test.py`, `selection_trace.py` and `rollover_test.py` need an X display,
and they replace whatever is on your clipboard and in your selection.
