import json
from . import __version__
from .runner import main

if __name__ == '__main__':
    print(json.dumps({'event':'sct_delivery_started','version':__version__}),flush=True)
    raise SystemExit(main())
