
import sys
import os

# Add parent directory to path to import fast_runtime
sys.path.append(os.getcwd())

from fast_runtime import FastRuntime

def test_runtime_imports():
    print("--- Testing FastRuntime with Imports (Register VM) ---")
    
    # Test 1: pyimport (Python module)
    source_pyimport = """
pyimport math
print("Math Pi from pyimport:", math.pi)

# Test import as
pyimport datetime as dt
now = dt.datetime.now()
print("Year from datetime:", now.year)
"""
    
    rt = FastRuntime()
    print("\nRunning pyimport test...")
    rt.run(source_pyimport, optimize=True)

    # Test 2: namespace/class (Fast module simulation)
    # We'll create a .fast file to import
    with open("mymodule.fast", "w") as f:
        f.write("""
namespace MyMod:
    def hello(name):
        return "Hello from MyMod, " + name
    
    val = 42
""")

    source_fastimport = """
import mymodule
print("MyMod val:", mymodule.MyMod.val)
print(mymodule.MyMod.hello("User"))
"""
    
    print("\nRunning fast import test...")
    rt.run(source_fastimport, optimize=True)
    
    # Cleanup
    if os.path.exists("mymodule.fast"):
        os.remove("mymodule.fast")

if __name__ == "__main__":
    test_runtime_imports()
