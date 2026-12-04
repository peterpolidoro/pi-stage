#!/usr/bin/env python3
"""With limits evaluated and both limit inputs active (empty socket), does the
controller still put out PWM? Open loop, then closed loop."""
import pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import pwm_probe as pp
from pwm_probe import GCSUSB, SrCapture, CHANNELS, capture, describe

out = pathlib.Path(sys.argv[1]); a = 1
with GCSUSB(allow_write=True) as g:
    def q(c): return g.ask(c).decode().strip().replace("\n", " | ")
    def snap(tag):
        path = out / f"limit_{tag}.sr"
        capture(path, 50_000_000, 2_000_000, "")
        cap = SrCapture(path); planes = cap.planes(list(CHANNELS))
        for ch in ("CH0", "CH2"):
            print(f"    {ch} {CHANNELS[ch]:11s} {describe(planes[ch], cap.samplerate)}")
    q("ERR?")
    try:
        g.send(f"SPA {a} 0x32 0"); print("limits evaluated: ERR?", q("ERR?"), " status", q(f"SRG? {a} 1"), " LIM?", q(f"LIM? {a}"))
        print("ERR? again:", q("ERR?"))
        for v in (16384, -16384):
            g.send(f"SMO {a} {v}"); e = q("ERR?"); time.sleep(0.3)
            print(f"open loop SMO {v}: ERR? {e}  SMO? {q(f'SMO? {a}')}  status {q(f'SRG? {a} 1')}")
            snap(f"smo_{v}")
        g.send(f"SMO {a} 0"); q("ERR?")
        # closed loop: reference mode off so a relative move is allowed
        g.send(f"RON {a} 0"); print("RON 0: ERR?", q("ERR?"))
        g.send(f"POS {a} 51"); print("POS 51: ERR?", q("ERR?"))
        g.send(f"SVO {a} 1"); e = q("ERR?"); time.sleep(0.2)
        print(f"SVO 1: ERR? {e}  SVO? {q(f'SVO? {a}')}  status {q(f'SRG? {a} 1')}")
        for d in (0.1, -0.1):
            g.send(f"MVR {a} {d}"); e = q("ERR?"); time.sleep(0.3)
            print(f"closed loop MVR {d}: ERR? {e}  SVO? {q(f'SVO? {a}')}  MOV? {q(f'MOV? {a}')}  POS? {q(f'POS? {a}')}  status {q(f'SRG? {a} 1')}")
            snap(f"mvr_{d}")
            print("    ERR? after:", q("ERR?"), " SVO?", q(f"SVO? {a}"))
            g.send(f"SVO {a} 1"); q("ERR?"); time.sleep(0.2)
    finally:
        for c in (f"SVO {a} 0", f"SMO {a} 0", f"RON {a} 1"):
            g.send(c)
        print("cleanup: ERR?", q("ERR?"), " SVO?", q(f"SVO? {a}"), " SMO?", q(f"SMO? {a}"))
