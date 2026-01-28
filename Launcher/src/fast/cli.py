import argparse
import sys
import os
from .fast_runtime import FastRuntime
from .vm import Bytecode

def compile_script(runtime, file_path, output_path=None):
    if not output_path:
        output_path = file_path.rsplit('.', 1)[0] + '.fastc'
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            source = f.read()
        bytecode = runtime.compile(source)
        bytecode.save(output_path)
        print(f"Successfully compiled {file_path} to {output_path}")
    except Exception as e:
        print(f"Compilation error: {e}")
        sys.exit(1)

def run_script(runtime, file_path):
    try:
        if file_path.endswith('.fastc'):
            # Load and run pre-compiled bytecode
            bytecode = Bytecode.load(file_path)
            runtime.run(bytecode)
        else:
            # Compile and run source code
            with open(file_path, 'r', encoding='utf-8') as f:
                source = f.read()
            bytecode = runtime.compile(source)
            runtime.run(bytecode)
    except Exception as e:
        print(f"Runtime error: {e}")
        sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description="Fast DSL Execution Tool")
    parser.add_argument('-I', '--include', action='append', help='Add directory to module search path')
    
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # Run command
    run_parser = subparsers.add_parser('run', help='Run a .fast or .fastc file')
    run_parser.add_argument('file', nargs='?', help='Path to the script file')
    run_parser.add_argument('-c', '--code', help='Run Fast code directly from string')
    run_parser.add_argument('args', nargs=argparse.REMAINDER, help='Arguments for the script')

    # Compile command
    compile_parser = subparsers.add_parser('compile', help='Compile a .fast file to .fastc')
    compile_parser.add_argument('file', help='Path to the source file')
    compile_parser.add_argument('-o', '--output', help='Output path for bytecode')

    args = parser.parse_args()

    # Ініціалізуємо рантайм
    runtime = FastRuntime(script_args=args.args if args.command == 'run' else None)
    
    # Додаємо шляхи пошуку
    if args.include:
        for path in args.include:
            runtime.add_search_path(path)

    if args.command == 'run':
        if getattr(args, 'code', None):
            runtime.run(args.code)
        elif args.file:
            run_script(runtime, args.file)
        else:
            print("Error: No file or code provided to run.")
            sys.exit(1)
    elif args.command == 'compile':
        compile_script(runtime, args.file, args.output)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
