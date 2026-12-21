#!/usr/bin/python3
"""
"Hands off" notices for the tests that open windows.

Those tests open rfc6238tok windows, press their buttons from the script
and overwrite the clipboard and the selection, so a person using the
desktop at the same time could disturb them or be surprised.  This
module warns in the terminal, gives 5 seconds to abort with Ctrl-C, and
shows a small notice window for as long as the test runs.

Use from a test:

    import testnotice
    testnotice.warn_and_wait('gui_test.py', 'about 10 seconds')
    notice = testnotice.start_notice('gui_test.py', 10)
    try:
        ...run the test...
    finally:
        testnotice.stop_notice(notice)
    testnotice.finished(ok)

Run as a program (by start_notice), it is the notice window itself:
    testnotice.py --window PARENT_PID SECONDS TEXT
"""

import os
import subprocess
import sys
import time

TITLE = 'rfc6238tok tests running'


def warn_and_wait(name, duration_text, wait=5):
    """warn in the terminal, then count down; Ctrl-C aborts (status 1)"""
    print()
    print('=' * 70)
    print('Automated window test: ' + name)
    print('It opens rfc6238tok windows and presses their buttons by itself,')
    print('and it OVERWRITES YOUR CLIPBOARD AND SELECTION.')
    print("Please don't click, type, select text or copy until it says")
    print("it's finished.  It takes " + duration_text + '.')
    print('=' * 70)
    try:
        for n in range(wait, 0, -1):
            print('Starting in %d s, press Ctrl-C to abort...' % n)
            sys.stdout.flush()
            time.sleep(1)
    except KeyboardInterrupt:
        print('\nAborted; nothing was started.')
        sys.exit(1)
    print()
    sys.stdout.flush()


def start_notice(text, seconds):
    """start the notice window in its own process and return it"""
    return subprocess.Popen(
        [sys.executable, '-I', os.path.abspath(__file__), '--window',
         str(os.getpid()), str(int(seconds)), text])


def stop_notice(proc):
    """close a notice window started by start_notice()"""
    if proc is not None and proc.poll() is None:
        proc.terminate()
        proc.wait()


def finished(ok=None):
    """ok: True, False, or None for a test with no pass/fail result"""
    print()
    print('=' * 70)
    if ok is None:
        print('Test finished.  You can use the desktop again.')
    else:
        print('Test finished: %s.  You can use the desktop again.'
              % ('passed' if ok else 'FAILED'))
    print('Your clipboard and selection were overwritten by the test.')
    print('=' * 70)
    sys.stdout.flush()


def notice_window(parent_pid, seconds, text):
    """the notice window: stays on top, doesn't take the focus, counts
    down the estimated time, and closes if the test process goes away"""
    import signal
    from tkinter import Tk, Label, TclError

    # Ctrl-C in the terminal reaches this process too; let the test
    # close the window instead of printing a traceback here
    signal.signal(signal.SIGINT, signal.SIG_IGN)

    root = Tk()
    root.title(TITLE)
    root.configure(bg='#fff3b0')
    try:
        # a notification window: window managers don't give it the
        # keyboard focus (X11 only, hence the try)
        root.attributes('-type', 'notification')
    except TclError:
        pass
    root.attributes('-topmost', True)

    Label(root, text='Automated test in progress', bg='#fff3b0',
          font=('Helvetica', 16, 'bold')).pack(padx=16, pady=(12, 4))
    Label(root, text="Please don't click, type, select or copy\n"
                     'until the test says it has finished.',
          bg='#fff3b0', font=('Helvetica', 12)).pack(padx=16)
    Label(root, text=text, bg='#fff3b0',
          font=('Helvetica', 11, 'italic')).pack(padx=16, pady=(8, 0))
    left = Label(root, bg='#fff3b0', font=('Helvetica', 12))
    left.pack(padx=16, pady=(4, 12))

    root.update_idletasks()
    x = root.winfo_screenwidth() - root.winfo_reqwidth() - 20
    root.geometry('+%d+%d' % (x, 40))

    end = time.time() + seconds

    def tick():
        try:
            os.kill(parent_pid, 0)
        except OSError:
            root.destroy()          # the test is gone; don't linger
            return
        remaining = int(end - time.time() + 0.5)
        if remaining > 0:
            left['text'] = 'about %d s left' % remaining
        else:
            left['text'] = 'finishing...'
        root.after(1000, tick)

    tick()
    root.mainloop()


if __name__ == '__main__' and sys.argv[1:2] == ['--window']:
    notice_window(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
