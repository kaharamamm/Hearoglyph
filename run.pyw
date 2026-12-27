import sys

from hearoglyph.app import main, selftest

if __name__ == "__main__":
    if sys.argv[1:2] == ["--selftest"] and len(sys.argv) == 4:
        selftest(*sys.argv[2:])
    else:
        main()
