from fast_runtime import FastRuntime

def test_terminate():
    rt = FastRuntime()
    print("Main: Starting runtime that will terminate itself...")
    
    code = """
print("Fast: Hello, I will terminate now with code 42")
terminate(42)
print("Fast: This should NOT be printed")
"""
    result = rt.run(code)
    print(f"Main: Runtime finished with result: {result}")
    
    if result == 42:
        print("Main: Success! Runtime terminated with code 42 and didn't stop Python.")
    else:
        print(f"Main: Error! Expected result 42, but got {result}")

if __name__ == "__main__":
    test_terminate()
