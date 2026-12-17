#!/usr/bin/env python3
"""Execute chapter notebooks in a clean kernel and save them with their outputs.

    python tools/run_notebooks.py data-science/ch05.ipynb [more.ipynb ...]

Each notebook runs in its own new kernel from its own folder (as in Colab and nbmake).
Exits non-zero if any cell raises an error.

Before saving, stderr chunks that are only the Java/Spark start-up log (JVM options, Ivy
fetching the JDBC driver, Spark's log4j banner, Hadoop native-library warning, and Ivy's
one-line "loading settings" note on stdout) are removed:
they depend on the machine and are not part of the book's output. Other stderr is kept.
"""

import re
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient

JVM_NOISE = re.compile(
    r"^(Picked up (JAVA_TOOL_OPTIONS|_JAVA_OPTIONS)|WARNING: Using incubator modules|"
    r":: |Ivy Default Cache|The jars for the packages|org\.postgresql#|\tconfs:|\tfound |"
    r"\t:: |\t[-|]|\t\||\torg\.|downloading https://repo|\t\[SUCCESSFUL|"
    r"\d\d/\d\d/\d\d \d\d:\d\d:\d\d WARN (NativeCodeLoader|Utils)|"
    r"Using Spark's default log4j|Setting default log level|To adjust logging level|"
    r"\t\d+ artifacts copied|\[Stage \d+:|\s*$)"
)

# Volume 2's Part runners print the JVM's stderr through stdout, so the same start-up
# lines (only these exact forms) are also removed from inside stdout chunks.
STDOUT_NOISE = re.compile(
    r"^(Picked up (JAVA_TOOL_OPTIONS|_JAVA_OPTIONS): |"
    r"WARNING: Using incubator modules: |:: loading settings :: |"
    r"\d\d/\d\d/\d\d \d\d:\d\d:\d\d WARN (NativeCodeLoader|Utils|ResolveWriteToStream): |"
    r"Using Spark's default log4j profile: |Setting default log level to |"
    r"To adjust logging level use sc\.setLogLevel)"
)

ANSI = re.compile(r"\x1b\[[0-9;]*m")  # terminal colours (pytest under a Jupyter kernel)


def strip_jvm_noise(nb):
    for cell in nb.cells:
        if cell.cell_type != "code":
            continue
        keep = []
        for o in cell.get("outputs", []):
            if o.output_type == "stream" and o.name == "stdout":
                # Ivy writes this one line to the JVM's stdout when Spark starts
                lines = [x for x in o.text.split("\n") if x.strip()]
                if lines and all(STDOUT_NOISE.match(x) for x in lines):
                    continue
                o.text = ANSI.sub(
                    "",
                    "\n".join(
                        x for x in o.text.split("\n") if not STDOUT_NOISE.match(x)
                    ),
                )
            if o.output_type == "stream" and o.name == "stderr":
                text = o.text.replace("\r", "\n")
                if all(JVM_NOISE.match(line) for line in text.split("\n")):
                    continue
            keep.append(o)
        cell.outputs = keep


def main(paths):
    failed = []
    for p in map(Path, paths):
        t0 = time.time()
        nb = nbformat.read(p, as_version=4)
        client = NotebookClient(
            nb,
            timeout=3600,
            kernel_name="python3",
            resources={"metadata": {"path": str(p.parent.resolve())}},
        )
        try:
            client.execute()
            status = "OK"
        except Exception as exc:  # keep the partial outputs for diagnosis
            status = f"ERROR {type(exc).__name__}"
            failed.append(str(p))
        strip_jvm_noise(nb)
        nbformat.write(nb, p)
        print(f"{p}: {status} ({time.time() - t0:.0f} s)", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--strip-only"]:  # clean saved notebooks without running them
        for p in sys.argv[2:]:
            nb = nbformat.read(p, as_version=4)
            strip_jvm_noise(nb)
            nbformat.write(nb, p)
        sys.exit(0)
    sys.exit(main(sys.argv[1:]))
