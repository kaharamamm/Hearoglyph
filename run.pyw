import sys

from hearoglyph.app import main, selftest

if __name__ == "__main__":
    if sys.argv[1:2] == ["--selftest"] and len(sys.argv) == 4:
        selftest(*sys.argv[2:])
    elif sys.argv[1:2] == ["--selftest-assistant"] and len(sys.argv) == 3:
        from hearoglyph.assistant.setup import selftest as assistant
        assistant(sys.argv[2])
    elif sys.argv[1:] == ["--record"]:
        from hearoglyph.assistant.record import main as record
        record()
    else:
        main()
