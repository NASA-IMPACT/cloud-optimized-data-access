# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "pyarrow==26.0.1",
#     "obstore==0.12.0",
# ]
# ///
"""Publish a ``dmrpp.scan`` result as one Parquet file, with its summary and a README.

The scan writes one gzipped CSV per collection (``sidecars/<short_name>.csv.gz``,
every value a string). This joins them into a single ``sidecars.parquet`` with
typed columns and the collection on every row, so the whole list can be queried
in one place:

    uv run dmrpp/export_scan.py scan --dest s3://nasa-eodc-public/dmrpp/int16-scan-2026-11-25/

``--dest`` may also be a local directory. Uploads use the default AWS
credentials of the machine it runs on. Run it where the scan's ``sidecars/``
files are; they are not in the repository.

The destination must be empty. The run lists it first and stops, before it
builds anything, if there is any object under the prefix (or any file in the
local directory), whatever its name: it will not add files beside something
else. Each file is then written with a create-only put, which S3 refuses when
the key exists. To publish again, use a new prefix.

``--dry-run`` does everything but write to the destination: it lists it, builds
and checks the files in ``--work``, and prints what it would write.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import sys
import urllib.parse
from pathlib import Path
from typing import Any

import obstore
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from obstore.store import LocalStore, S3Store

FILES = ["sidecars.parquet", "summary.csv", "README.md"]

SCHEMA = pa.schema(
    [
        pa.field("concept_id", pa.dictionary(pa.int16(), pa.string()), nullable=False),
        pa.field("short_name", pa.dictionary(pa.int16(), pa.string()), nullable=False),
        pa.field("s3_url", pa.string(), nullable=False),
        pa.field("bucket", pa.dictionary(pa.int16(), pa.string()), nullable=False),
        pa.field("key", pa.string(), nullable=False),
        pa.field("size", pa.int64()),
        pa.field("last_modified", pa.timestamp("us", tz="UTC")),
        pa.field("kind", pa.dictionary(pa.int16(), pa.string()), nullable=False),
        pa.field("flagged", pa.bool_()),
        pa.field("dmrpp_version", pa.string()),
        pa.field("fullnamepath", pa.bool_()),
    ]
)

README = """# DMR++ sidecars of the {collections} PO.DAAC collections with the Int16 fault

Context: https://github.com/OPENDAP/hyrax/issues/17

Every object named `*.dmrpp` under the S3 prefix of the {collections} PO.DAAC
collections in which signed 8-bit variables were found declared as `Int16`,
scanned in us-west-2 on 2026-11-24 and 25. Each one's first 8 KB was read;
sidecars were not compared with their data files here.

## Files

- `sidecars.parquet`: one row per `*.dmrpp` object ({rows:,} rows).
- `summary.csv`: one row per collection, with counts.

## Columns of `sidecars.parquet`

| Column | Meaning |
|---|---|
| `concept_id`, `short_name` | the CMR collection |
| `s3_url` | the sidecar, `s3://<bucket>/<key>` |
| `bucket`, `key` | the same, split |
| `size` | the sidecar's size in bytes |
| `last_modified` | S3 last-modified time (UTC) |
| `kind` | `flagged`, `clear`, `not_a_sidecar`, or `error: ...` when the read failed |
| `flagged` | true when the sidecar has no `dmrpp:version` attribute and its variables carry `fullnamepath` attributes; false for non-sidecars; null when the read failed |
| `dmrpp_version` | the `dmrpp:version` value; null when the sidecar has none, and for non-sidecars and errors |
| `fullnamepath` | whether the variables carry `fullnamepath` attributes; null for non-sidecars and errors |

The data file is `s3_url` without the trailing `.dmrpp`.

## What "flagged" means

It is a fingerprint, not a comparison with each file. 104 granules were compared
with their data files: each of the 71 flagged ones declares every signed 8-bit
variable as `Int16`, and none of the 33 others does.

## Not covered

Other DAACs, and PO.DAAC collections marked deprecated in CMR (CMR's default
search leaves those out).

## Totals

{totals}
"""


def read_rows(path: Path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", newline="", encoding="utf-8") as f:
        yield from csv.DictReader(f)


def boolean(value: str) -> bool | None:
    return {"True": True, "False": False}.get(value)


def table_for(collection: dict[str, str], path: Path) -> pa.Table:
    parsed = urllib.parse.urlparse(collection["prefix"])
    bucket = parsed.netloc
    rows = list(read_rows(path))
    keys = [r["path"] for r in rows]
    columns = {
        "concept_id": [collection["concept_id"]] * len(rows),
        "short_name": [collection["short_name"]] * len(rows),
        "s3_url": [f"s3://{bucket}/{k}" for k in keys],
        "bucket": [bucket] * len(rows),
        "key": keys,
        "size": [int(r["size"]) if r["size"] else None for r in rows],
        "last_modified": pc.cast(
            pa.array([r["last_modified"] or None for r in rows], pa.string()), pa.timestamp("us", tz="UTC")
        ),
        "kind": [r["kind"] for r in rows],
        "flagged": [None if r["kind"].startswith("error") else r["kind"] == "flagged" for r in rows],
        "dmrpp_version": [r["dmrpp_version"] or None for r in rows],
        "fullnamepath": [boolean(r["fullnamepath"]) for r in rows],
    }
    return pa.table(
        {name: pa.array(columns[name]) if name != "last_modified" else columns[name] for name in columns}
    ).cast(SCHEMA)


def destination(dest: str, create: bool = True) -> tuple[Any, str, str]:
    """(store, key prefix, name to print) for ``--dest``. The store is None for a
    local directory that is not there when ``create`` is false."""
    if dest.lower().startswith("s3://"):
        parsed = urllib.parse.urlparse(dest)
        if not parsed.netloc:
            raise SystemExit(f"no bucket in {dest}")
        prefix = parsed.path.strip("/")
        return S3Store(parsed.netloc, region="us-west-2"), prefix, f"s3://{parsed.netloc}/{prefix}".rstrip("/")
    if not create and not Path(dest).exists():
        return None, "", dest.rstrip("/")
    return LocalStore(Path(dest), mkdir=create), "", dest.rstrip("/")


def already_there(store: Any, prefix: str, show: int = 5) -> list[str]:
    """The first few objects under the destination, which has to be empty."""
    found: list[str] = []
    if store is None:
        return found
    for page in obstore.list(store, prefix=prefix or None, chunk_size=show):
        found += [str(m["path"]) for m in page]
        if found:
            break
    return found[:show]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("scan", type=Path, help="the scan's --out directory: summary.csv and sidecars/")
    p.add_argument("--dest", required=True, help="s3://bucket/prefix/ or a local directory")
    p.add_argument("--work", type=Path, default=Path("export"), help="local directory for the files before upload")
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="check the destination and build the files in --work, but write nothing to the destination",
    )
    args = p.parse_args(argv)

    store, prefix, shown = destination(args.dest, create=not args.dry_run)
    if found := already_there(store, prefix):
        print(f"{shown} is not empty (it has {', '.join(found)}); nothing written.", file=sys.stderr)
        print("The destination has to be empty: give a prefix nothing else uses.", file=sys.stderr)
        return 1

    with (args.scan / "summary.csv").open(newline="", encoding="utf-8") as f:
        collections = list(csv.DictReader(f))
    if failed := [c["short_name"] for c in collections if c["error"]]:
        print(f"the scan did not finish for {', '.join(failed)}; rerun it before exporting", file=sys.stderr)
        return 1
    args.work.mkdir(parents=True, exist_ok=True)
    parquet = args.work / "sidecars.parquet"
    total = 0
    with pq.ParquetWriter(parquet, SCHEMA, compression="zstd") as writer:
        for collection in sorted(collections, key=lambda c: c["short_name"]):
            name = collection["short_name"]
            path = next(
                (
                    p
                    for p in (args.scan / "sidecars" / f"{name}.csv.gz", args.scan / "sidecars" / f"{name}.csv")
                    if p.exists()
                ),
                None,
            )
            if path is None:
                print(f"no sidecar list for {name}", file=sys.stderr)
                return 1
            table = table_for(collection, path)
            expected = int(collection["sidecars"])  # every row the scan wrote, non-sidecars and unreadable included
            if table.num_rows != expected:
                print(f"{name}: {table.num_rows:,} rows, summary says {expected:,}", file=sys.stderr)
                return 1
            flagged = pc.sum(table["flagged"]).as_py() or 0
            if flagged != int(collection["flagged"]):
                print(f"{name}: {flagged:,} flagged rows, summary says {collection['flagged']}", file=sys.stderr)
                return 1
            writer.write_table(table, row_group_size=1_000_000)
            total += table.num_rows
            print(f"{name}: {table.num_rows:,}", file=sys.stderr, flush=True)

    count = {
        k: sum(int(c[k]) for c in collections) for k in ("sidecars", "flagged", "clear", "not_a_sidecar", "unreadable")
    }
    totals = (
        f"{len(collections)} collections, {count['sidecars']:,} objects named `*.dmrpp`: "
        f"{count['flagged']:,} flagged, {count['clear']:,} clear, "
        f"{count['not_a_sidecar']:,} not DMR++ documents, {count['unreadable']:,} that could not be read."
    )
    (args.work / "README.md").write_text(
        README.format(collections=len(collections), rows=total, totals=totals), encoding="utf-8"
    )
    (args.work / "summary.csv").write_bytes((args.scan / "summary.csv").read_bytes())
    print(f"{total:,} rows; {totals}", file=sys.stderr)

    for name in FILES:
        key = f"{prefix}/{name}" if prefix else name
        if args.dry_run:
            size = (args.work / name).stat().st_size
            print(f"dry run: would write {shown}/{name} ({size:,} bytes)", file=sys.stderr)
            continue
        try:
            obstore.put(store, key, args.work / name, mode="create")  # create-only: refused if the key exists
        except obstore.exceptions.AlreadyExistsError:
            print(f"{shown}/{name} appeared since the run began; not replaced. Stopping.", file=sys.stderr)
            return 1
        print(f"wrote {shown}/{name}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
