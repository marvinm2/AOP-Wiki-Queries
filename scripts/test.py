#!/usr/bin/env python3
"""Check that the migrated .ttl examples return what the .rq files returned.

Adapted from wikipathways/SPARQLQueries scripts/compare_live.py (commit 931c654).

For every .ttl that has an .rq alias (snorql:alias), run the .rq query (its
{{param}} placeholders filled with the .ttl's default values, or left empty for an
optional parameter, and the PREFIX lines the editor used to add) and
the .ttl query against the endpoint, and compare the result columns and the
rows (as a multiset). Also prints both run times, to spot VALUES blocks that
Virtuoso handles more slowly than the constants they replaced.

Usage, from the repository root:

    python scripts/compare_live.py [--only AOPQ032] [--workers 4]
"""

import argparse
import collections
import concurrent.futures
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import migrate_rq_to_ttl as migrate  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
SH = Namespace("http://www.w3.org/ns/shacl#")
SCHEMA = Namespace("https://schema.org/")
SNORQL = Namespace("https://w3id.org/snorql/ns#")
OWL_DEPRECATED = "http://www.w3.org/2002/07/owl#deprecated"


def run(endpoint, query, timeout):
    data = urllib.parse.urlencode({"query": query}).encode()
    req = urllib.request.Request(endpoint, data=data, headers={
        "Accept": "application/sparql-results+json", "User-Agent": "aop-wiki-queries-migration-check"})
    start = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        doc = json.loads(r.read().decode("utf-8"))
    secs = time.time() - start
    print(doc)
    return doc

    #cols = doc.get("head", {}).get("vars", [])
    #
    #rows = collections.Counter(
    #    json.dumps({k: (v.get("type"), v.get("value"), v.get("datatype"), v.get("xml:lang"))
    #                for k, v in b.items()}, sort_keys=True)
    #    for b in doc.get("results", {}).get("bindings", []))
    #return cols, rows, secs


def prepareAndRun(ttl, timeout=180):
    print(ttl)
    g = Graph().parse(ttl, format="turtle")
    s = next(g.subjects(DCTERMS.identifier, None))
    ident = str(g.value(s, DCTERMS.identifier))
    alias = g.value(s, SNORQL.alias)
    
    if any(str(p) == OWL_DEPRECATED for p in g.predicates(s, None)):
        print('OWL_DEPRECATED')
        return None

    target = str(g.value(s, SCHEMA.target))
    new_q = str(g.value(s, SH.select))
    defaults = {str(g.value(p, SH.path)).split("#")[-1]: str(g.value(p, SH.defaultValue) or "")
                for p in g.objects(s, SH.parameter)}
    try:
        return run(target, new_q, timeout)
    except Exception as e:
        print(f"query failed: {str(e)[:100]}")
        return None
   

def main(ttl):
    print(f'ttl:{ttl}')
    #ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    #ap.add_argument("--only", nargs="*", help="identifiers to compare")
    #ap.add_argument("--workers", type=int, default=4)
    #ap.add_argument("--timeout", type=int, default=180)
    #args = ap.parse_args()
    support = {"collection.ttl", "categories.ttl", "contributors.ttl"}
    prepareAndRun(ttl)



if __name__ == "__main__":
   ttl=sys.argv[1]
   main(ttl)
