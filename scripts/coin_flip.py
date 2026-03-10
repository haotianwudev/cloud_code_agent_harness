"""
Standalone implementation: wait 5 seconds, return 0 or 1 with 50/50 probability.
Prints a JSON object to stdout.
"""
import json
import random
import time

time.sleep(5)
result = random.randint(0, 1)
print(json.dumps({"result": result}))
