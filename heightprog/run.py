"""HeightProg on AltiBench: heightprog.bank_io with the AltiBench GeoDSL (heightprog.geodsl).

    python -m heightprog.run gen  --bank questions.jsonl --out programs.jsonl [--prompt full|notes|grammar]
    python -m heightprog.run exec --bank questions.jsonl --programs programs.jsonl --tiles TILES [layers] --out exec.jsonl

heightprog.geodsl is registered under the name of heightprog.geodsl_base before the writer and the executor are
imported, so both use its layers, functions, answer forms and context parsing. The prompt sentence on comparisons
also allows them inside yes_no. For execution with the GLO-30 ground use heightprog.ground_sensor.
"""
import os
import sys

from heightprog import geodsl

sys.modules["heightprog.geodsl_base"] = geodsl
from heightprog import writer

writer.GRAMMAR = writer.GRAMMAR.replace("only allowed as the first argument of ifelse.",
                                        "only allowed as the first argument of ifelse or yes_no.")
from heightprog import bank_io

if __name__ == "__main__":
    bank_io.main()
