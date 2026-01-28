import sys
import os
from vm import VM, Bytecode
from compiler import compile_dsl
from api import get_std_env

def main():
    if len(sys.argv) < 2:
        print("Usage: py main.py <file.fast>")
        return

    file_path = sys.argv[1]
    if not os.path.exists(file_path):
        print(f"Error: File {file_path} not found.")
        return

    with open(file_path, 'r', encoding='utf-8') as f:
        source = f.read()

    # Use the rich standard environment from api.py
    globals_env = get_std_env()

    try:
        bytecode = compile_dsl(source)
        # Use the same dict for globals and locals at top-level to match Python-like behavior
        vm = VM(globals_env, locals_dict=globals_env)
        vm.run(bytecode)
    except Exception as e:
        print(f"Error during execution: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
