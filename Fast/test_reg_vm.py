
import sys
import os

# Add parent directory to path to import compiler and vm2
sys.path.append(os.getcwd())

from compiler import Compiler
from vm2 import VM, Bytecode

def test_basic():
    print("--- Testing Basic Register Operations ---")
    source = """x = 10
y = 20
z = x + y
print("x + y =", z)

if z > 20:
    print("z is greater than 20")
else:
    print("z is not greater than 20")

count = 0
while count < 3:
    print("LOOP count is", count)
    count = count + 1
    print("LOOP count after inc is", count)
    
for i in [1, 2, 3]:
    print("for loop item:", i)
    
def greet(name):
    return "Hello, " + name

def add_ints(a: int, b: int):
    return a + b

msg = greet("Register VM")
print(msg)

print("add_ints(5, 10) =", add_ints(5, 10))
try:
    add_ints(5, "10")
except TypeError as e:
    print("Caught expected type error:", e)

try:
    1 / 0
except Exception as e:
    print("Caught exception:", e)
"""
    
    compiler = Compiler()
    bc = compiler.compile(source)
    
    # Save for debugging
    bc.save("test_reg.fastc")
    
    # Run disassembler to see what we got
    from fast_dis import disassemble
    disassemble(bc)
    
    print("\n--- Running VM ---")
    vm = VM(globals_env={'print': print, 'Exception': Exception, 'int': int, 'TypeError': TypeError})
    vm.run(bc)

def test_multi_except():
    print("\n--- Testing Multiple Exception Handlers ---")
    source = """
def test_exc(val):
    try:
        if val == 1:
            raise TypeError("type error")
        elif val == 2:
            raise ValueError("value error")
        else:
            print("No error")
    except TypeError as e:
        print("Caught TypeError:", e)
    except ValueError as e:
        print("Caught ValueError:", e)
    except Exception as e:
        print("Caught General Exception:", e)

test_exc(1)
test_exc(2)
test_exc(3)
"""
    compiler = Compiler()
    bc = compiler.compile(source)
    
    from fast_dis import disassemble
    disassemble(bc)
    
    print("\n--- Running VM ---")
    vm = VM(globals_env={'print': print, 'Exception': Exception, 'TypeError': TypeError, 'ValueError': ValueError})
    vm.run(bc)

def test_bool_ops():
    print("\n--- Testing Boolean Operations (and/or) ---")
    source = """
def test_logic(a, b):
    print("Testing logic with", a, b)
    if a and b:
        print("  a and b is True")
    else:
        print("  a and b is False")
        
    if a or b:
        print("  a or b is True")
    else:
        print("  a or b is False")
        
    # Test short-circuiting
    def get_true():
        print("  get_true called")
        return True
        
    def get_false():
        print("  get_false called")
        return False
        
    print("Testing short-circuit 'False and get_true()':")
    x = False and get_true()
    print("Result:", x)
    
    print("Testing short-circuit 'True or get_false()':")
    y = True or get_false()
    print("Result:", y)

test_logic(True, True)
test_logic(True, False)
test_logic(False, True)
test_logic(False, False)
"""
    compiler = Compiler()
    bc = compiler.compile(source)
    
    from fast_dis import disassemble
    disassemble(bc)
    
    print("\n--- Running VM ---")
    vm = VM(globals_env={'print': print, 'True': True, 'False': False})
    vm.run(bc)

def test_optimizer():
    print("\n--- Testing Peephole Optimizer ---")
    # Test 1: JUMP to next instruction
    # Test 2: Jump to Jump
    # Test 3: MOVE R(x), R(x)
    source = """
def test_opt():
    x = 1
    if True:
        x = 2
    else:
        x = 3
    
    # MOVE optimization will happen in assignments if registers match
    # Short-circuit logic often generates jumps to jumps
    if True or False:
        print("True or False is True")
    
    return x

print("test_opt() =", test_opt())
"""
    compiler = Compiler()
    bc = compiler.compile(source, optimize=True)
    
    from fast_dis import disassemble
    disassemble(bc)
    
    print("\n--- Running VM ---")
    vm = VM(globals_env={'print': print, 'True': True, 'False': False})
    vm.run(bc)

def test_loops():
    print("\n--- Testing Loops (While/For) ---")
    source = """
print("Testing while loop:")
i = 0
while i < 5:
    print("  i =", i)
    i = i + 1

print("Testing for loop:")
items = [10, 20, 30]
for x in items:
    print("  x =", x)
"""
    compiler = Compiler()
    bc = compiler.compile(source, optimize=True)
    
    from fast_dis import disassemble
    disassemble(bc)
    
    print("\n--- Running VM ---")
    vm = VM(globals_env={'print': print, 'True': True, 'False': False, 'range': range})
    vm.run(bc)

def test_unpacking():
    print("\n--- Testing Unpacking ---")
    source = """
a, b = [1, 2]
print("a =", a, "b =", b)

x, (y, z) = [10, [20, 30]]
print("x =", x, "y =", y, "z =", z)

# In for loop
items = [[1, 2], [3, 4]]
for i, j in items:
    print("  i =", i, "j =", j)
"""
    compiler = Compiler()
    bc = compiler.compile(source, optimize=True)
    
    from fast_dis import disassemble
    disassemble(bc)
    
    print("\n--- Running VM ---")
    vm = VM(globals_env={'print': print, 'True': True, 'False': False})
    vm.run(bc)

def test_fstrings():
    print("\n--- Testing f-strings ---")
    source = """
name = "World"
age = 25
msg = f"Hello {name}, you are {age} years old."
print(msg)
"""
    compiler = Compiler()
    bc = compiler.compile(source, optimize=True)
    
    from fast_dis import disassemble
    disassemble(bc)
    
    print("\n--- Running VM ---")
    vm = VM(globals_env={'print': print, 'True': True, 'False': False, 'str': str})
    vm.run(bc)

def test_delete():
    print("\n--- Testing Delete ---")
    source = """
x = 10
print("x =", x)
del x
try:
    print("x after del =", x)
except Exception as e:
    print("Caught expected error after del:", e)

items = [1, 2, 3]
print("items =", items)
del items[1]
print("items after del items[1] =", items)

class Obj:
    pass

o = Obj()
o.attr = 42
print("o.attr =", o.attr)
del o.attr
try:
    print("o.attr after del =", o.attr)
except Exception as e:
    print("Caught expected error after del attr:", e)
"""
    compiler = Compiler()
    bc = compiler.compile(source)
    
    from fast_dis import disassemble
    disassemble(bc)
    
    print("\n--- Running VM ---")
    vm = VM(globals_env={'print': print, 'Exception': Exception, 'Obj': type('Obj', (), {})})
    vm.run(bc)

if __name__ == "__main__":
    test_basic()
    test_multi_except()
    test_bool_ops()
    test_optimizer()
    test_loops()
    test_unpacking()
    test_fstrings()
    test_delete()
