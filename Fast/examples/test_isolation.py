import time
from fast_runtime import FastRuntime, FastManager

def test_independent_runtimes():
    # Створюємо менеджер
    manager = FastManager()
    
    # 1. Створюємо два рантайми вручну
    rt1 = manager.create_runtime("ServiceA")
    rt2 = manager.create_runtime("ServiceB")
    
    print(f"Main: Created {rt1.name} and {rt2.name}")
    
    # 2. Виконуємо код у першому рантаймі (встановлюємо змінну)
    rt1.run("global_val = 'Data from A'")
    
    # 3. Перевіряємо, що у другому рантаймі цієї змінної НЕМАЄ (ізоляція)
    try:
        rt2.run("print(global_val)")
    except Exception:
        print("Main: Success! ServiceB cannot see variables from ServiceA")
        
    # 4. Динамічно додаємо функцію в один рантайм
    rt1.run("""
def greet():
    return 'Hello from A'
""")
    
    # 5. Виконуємо код, який використовує цю функцію
    result = rt1.run("return greet()")
    print(f"Main: ServiceA says: {result}")
    
    # 6. Видаляємо рантайм
    manager.remove_runtime("ServiceA")
    if manager.get_runtime("ServiceA") is None:
        print("Main: ServiceA successfully removed from manager")

    # 7. Демонстрація паралельного, але керованого виконання
    print("\nMain: Starting parallel but independent run...")
    
    code_a = """
for i in range(3):
    log('Process A iteration', i)
    sleep(0.5)
return 'A-Complete'
"""
    code_b = """
for i in range(3):
    log('Process B iteration', i)
    sleep(0.3)
return 'B-Complete'
"""
    
    results = manager.run_parallel({
        "Task1": code_a,
        "Task2": code_b
    })
    
    print(f"Main: Parallel results: {results}")

if __name__ == "__main__":
    test_independent_runtimes()
