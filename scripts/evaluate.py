"""
Standalone implementation: read an integer (0 or 1) from argv and return pass or fail.
Prints a JSON object to stdout.

Usage: python evaluate.py <0|1>
"""
import json
import sys

value = int(sys.argv[1])
verdict = "pass" if value == 1 else "fail"
print(json.dumps({"verdict": verdict}))
