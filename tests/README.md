# tests

Test scripts for rfc6238tok.  Each one finds `../rfc6238tok` by itself, so it
can be run from any directory.  They all use the RFC 6238 test secret
(`GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ`, the ASCII string "12345678901234567890"),
never a real seed.

- `check_logic.py`: no window.  Checks the codes against the RFC 6238 test
  vectors, the next code, the selection slicing and the base32 padding.
- `gui_test.py`: opens the real window for a few seconds and presses the copy
  buttons from the script.  Checks the clipboard, the selection, the button
  colors and what happens at rollover.
- `selection_trace.py`: opens the real window, runs the steps you give it
  (`cp`, `nextCp`, `xsel`, `exit`), and prints who owns the selection and the
  clipboard after each one.  Use it to see whether a clipboard manager takes
  the selection.  Needs python-xlib, and xsel for the `xsel` step.

`gui_test.py` and `selection_trace.py` need an X display, and they replace
whatever is on your clipboard and in your selection.
