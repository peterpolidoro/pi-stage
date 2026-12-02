"""Pieces shared by the USB and TCP GCS clients: the query guard, the standard
diagnostic query set, reply formatting and the command-line front end."""
import argparse
import sys

# Single-byte commands that only report state. #24 (stop all axes) is excluded.
SAFE_SINGLE_BYTE = {"#4", "#5", "#7", "#8"}

DIAGNOSTIC_QUERIES = [
    "*IDN?",     # identity and firmware version
    "ERR?",      # pending error code; this is what the red ERR LED reflects
    "VER?",      # ARM / DSP / FPGA firmware versions
    "#7",        # controller ready? (0xB1 = ready, 0xB0 = busy)
    "#4",        # status register, 16 bits per axis
    "#5",        # motion status bitmask
    "SAI? ALL",  # all axis identifiers, including deactivated ones
    "CST?",      # stage type assigned to each axis
    "SVO?",      # servo state
    "FRF?",      # referenced?
    "POS?",      # positions
    "LIM?",      # has limit switches?
    "IFC?",      # interface settings in use (IP address etc.)
    "IFS?",      # interface settings stored as power-on defaults
    "MAC?",      # stored macros
    "MAC DEF?",  # startup macro
    "ERR?",      # anything raised by the queries above
]


def is_query(cmd):
    """True if cmd only reads state (ERR? does clear the error it reports)."""
    words = cmd.split()
    if not words:
        return False
    if words[0].startswith("#"):
        return words[0] in SAFE_SINGLE_BYTE
    if words[0].endswith("?"):
        return True
    # MAC DEF? and MAC ERR? are queries spelled as sub-commands.
    return words[0].upper() == "MAC" and len(words) > 1 and words[1].endswith("?")


def reply_complete(buf):
    """Every GCS line ends in LF; all but the last line of a reply end in space + LF."""
    return buf.endswith(b"\n") and not buf.endswith(b" \n")


def format_reply(cmd, reply):
    text = reply.decode("latin-1")
    if cmd.startswith("#") and not text.strip().isprintable():
        text = reply.hex(" ")
    lines = text.rstrip("\n").split("\n") if reply else ["<no reply>"]
    out = [f"{cmd:10s} -> {lines[0].rstrip()}"]
    out += [f"{'':10s}    {line.rstrip()}" for line in lines[1:]]
    return "\n".join(out)


def run_cli(description, add_arguments, open_client):
    """Shared command line: send the given commands, or the diagnostic set.

    add_arguments(parser) adds the transport's own options; open_client(args)
    returns a connected client with ask(), send() and context-manager support.
    """
    parser = argparse.ArgumentParser(description=description)
    add_arguments(parser)
    parser.add_argument("commands", nargs="*", help="GCS commands (default: diagnostic set)")
    parser.add_argument("--allow-write", action="store_true",
                        help="permit commands that are not queries (motion, parameter changes, RBT)")
    args = parser.parse_args()
    try:
        client = open_client(args)
    except Exception as error:  # the transport's own error text is the useful part
        sys.exit(f"cannot open controller: {error}")
    with client:
        for cmd in args.commands or DIAGNOSTIC_QUERIES:
            if is_query(cmd) or cmd.startswith("#"):
                print(format_reply(cmd, client.ask(cmd)))
            else:
                client.send(cmd)
                print(f"{cmd:10s} -> (sent)")
