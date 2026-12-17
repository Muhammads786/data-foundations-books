"""Chapter 14 entry point; Chapter 15 exposes this same runner as a package."""
from sct_delivery.runner import main, run

if __name__ == '__main__':
    raise SystemExit(main())
