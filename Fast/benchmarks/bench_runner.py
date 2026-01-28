import time
import subprocess
import os
import sys

# Шлях до cli.py
CLI_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "cli.py"))
TEST_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "complex_test.fast"))
COMPILED_FILE = TEST_FILE + "c"

def run_command(cmd):
    start = time.perf_counter()
    result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
    end = time.perf_counter()
    return end - start, result.stdout, result.stderr

def main():
    print("=== Fast DSL Benchmark Runner ===")
    print(f"Test file: {os.path.basename(TEST_FILE)}")
    print("-" * 40)

    # 1. Режим: Компіляція + Виконання (On-the-fly)
    print("Mode 1: Direct run (compile + execute every time)")
    times_mode1 = []
    for i in range(3):
        t, out, err = run_command(f"py {CLI_PATH} run {TEST_FILE}")
        if "error" in err.lower() or "error" in out.lower():
            print(f"Error in run: {err or out}")
            break
        times_mode1.append(t)
        print(f"  Run {i+1}: {t:.4f}s")
    
    avg_mode1 = sum(times_mode1) / len(times_mode1)
    print(f"Average: {avg_mode1:.4f}s")
    print("-" * 40)

    # 2. Режим: Попередня компіляція
    print("Mode 2: Pre-compiled run (run .fastc directly)")
    
    # Спочатку компілюємо
    print("Compiling...")
    subprocess.run(f"py {CLI_PATH} compile {TEST_FILE}", shell=True)
    
    times_mode2 = []
    for i in range(3):
        t, out, err = run_command(f"py {CLI_PATH} run {COMPILED_FILE}")
        if "error" in err.lower() or "error" in out.lower():
            print(f"Error in run: {err or out}")
            break
        times_mode2.append(t)
        print(f"  Run {i+1}: {t:.4f}s")
    
    avg_mode2 = sum(times_mode2) / len(times_mode2)
    print(f"Average: {avg_mode2:.4f}s")
    print("-" * 40)

    # Порівняння
    diff = avg_mode1 - avg_mode2
    percent = (diff / avg_mode1) * 100
    
    print("Summary:")
    print(f"  Direct run:    {avg_mode1:.4f}s")
    print(f"  Compiled run:  {avg_mode2:.4f}s")
    print(f"  Speedup:       {diff:.4f}s ({percent:.1f}%)")
    
    if avg_mode2 < avg_mode1:
        print("\nConclusion: Pre-compiled mode is FASTER.")
    else:
        print("\nConclusion: Direct run is faster (unexpected, check overhead).")

if __name__ == "__main__":
    main()
