#!/usr/bin/env python3
"""Execute chapter notebooks in a clean kernel and save them with their outputs.

    python tools/run_notebooks.py data-science/ch05.ipynb [more.ipynb ...]

Each notebook runs in its own new kernel from its own folder (as in Colab and nbmake).
Exits non-zero if any cell raises an error.

    python tools/run_notebooks.py --chain data-science-applied

Runs every notebook of one book in book order in ONE lab (each still in its own kernel), as
the book's own lab run does. It builds the lab once instead of once per notebook, so it is
much faster; the setup cells are not executed and are saved without output. The workflow in
.github/workflows/notebooks.yml checks every notebook separately, from an empty machine.

    python tools/run_notebooks.py --check data-science-applied/ch09.ipynb
    python tools/run_notebooks.py --check --chain data-science-applied

Runs the same way, but leaves the saved notebooks as they are and compares each new output
with the saved one (the rules are in tools/compare_outputs.py). Exits non-zero if a cell
fails or a result differs.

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


ATTACH = """import sys
sys.path[:0] = [{kit!r}, {lab!r}]
from dflab import _install_display
_install_display({book!r})
del sys, _install_display"""


def saved_or_checked(nb, path, before, check):
    """Save the executed notebook, or compare it with the saved one. True if all is well."""
    strip_jvm_noise(nb)
    if not check:
        nbformat.write(nb, path)
        return True
    from compare_outputs import cell_text, classify

    good, n = True, 0
    for old, new in zip(before.cells, nb.cells):
        if new.cell_type != "code" or "dflab-setup" in new.metadata.get("tags", []):
            continue
        n += 1
        got, want = cell_text(new), cell_text(old)
        kind = classify(got, want, new.source)
        if kind == "MISMATCH":
            good = False
            print(f"{path}: result {n} differs\n--- saved\n{want}\n--- this run\n{got}")
    print(f"{path}: {n} results compared, {'all match' if good else 'NOT all match'}")
    return good


def chain(folder, check=False):
    """Execute all notebooks of one book in one lab; see the module docstring."""
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "kit"))
    import dflab

    book = Path(folder).name
    cfg = dflab.BOOKS[book]
    # Build the lab once, at Chapter 1, with every dataset the book needs.
    cfg["large_for"] = {1} if cfg.get("large_for") else set()
    work = dflab.setup_lab(book, 1)
    attach = ATTACH.format(
        kit=str(root / "kit"), lab=str(root / "kit" / "lab"), book=book
    )
    paths = dflab.notebooks(book)
    paths += [p for p in [root / book / "answers.ipynb"] if p.exists()]
    failed = []
    for p in paths:
        t0 = time.time()
        nb = nbformat.read(p, as_version=4)
        before = nbformat.read(p, as_version=4)
        setup = next(c for c in nb.cells if "setup_lab(" in c.source)
        printed, setup.source = setup.source, attach
        client = NotebookClient(
            nb,
            timeout=3600,
            kernel_name="python3",
            resources={"metadata": {"path": str(work)}},
        )
        try:
            client.execute()
            status = "OK"
        except Exception as exc:
            status = f"ERROR {type(exc).__name__}"
            failed.append(str(p))
        setup.source, setup.outputs, setup.execution_count = printed, [], None
        if not saved_or_checked(nb, p, before, check) and str(p) not in failed:
            failed.append(str(p))
            status = "DIFFERS"
        print(f"{p.relative_to(root)}: {status} ({time.time() - t0:.0f} s)", flush=True)
        if status.startswith("ERROR"):
            break  # later chapters need this one's tables
    return 1 if failed else 0


def main(paths, check=False):
    failed = []
    for p in map(Path, paths):
        t0 = time.time()
        nb = nbformat.read(p, as_version=4)
        before = nbformat.read(p, as_version=4)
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
        if not saved_or_checked(nb, p, before, check) and str(p) not in failed:
            failed.append(str(p))
            status = "DIFFERS"
        print(f"{p}: {status} ({time.time() - t0:.0f} s)", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--strip-only"]:  # clean saved notebooks without running them
        for p in sys.argv[2:]:
            nb = nbformat.read(p, as_version=4)
            strip_jvm_noise(nb)
            nbformat.write(nb, p)
        sys.exit(0)
    args = [a for a in sys.argv[1:] if a not in ("--check", "--chain")]
    check = "--check" in sys.argv
    if "--chain" in sys.argv:
        sys.exit(chain(args[0], check))
    sys.exit(main(args, check))
