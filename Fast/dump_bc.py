import pickle
import sys
import os

# Add current dir to sys.path to find vm module
sys.path.append(os.getcwd())
from vm import Bytecode

def dump_bytecode(bc, indent=0):
    prefix = "  " * indent
    print(f"{prefix}Names:")
    for i, name in enumerate(bc.names):
        print(f"{prefix} [{i}]: {name}")
    
    print(f"{prefix}Constants:")
    for i, c in enumerate(bc.constants):
        if isinstance(c, Bytecode):
            print(f"{prefix} [{i}]: <Nested Bytecode Object>")
            dump_bytecode(c, indent + 1)
        else:
            print(f"{prefix} [{i}]: {repr(c)}")

filename = sys.argv[1] if len(sys.argv) > 1 else 'test_dce.fastc'
with open(filename, 'rb') as f:
    bc = pickle.load(f)

print(f"Dumping {filename}:")
dump_bytecode(bc)
