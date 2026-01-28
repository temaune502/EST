import api

# 1. Додавання вбудованої функції з Python
def my_python_log(msg):
    print(f"[Python Log] {msg}")

fast = api.FastAPI()
fast.add_builtin("log", my_python_log)

# 2. Виконання коду та отримання результатів
dsl_code = """
x = 42
def hello(name):
    log("Привіт, " + name)
    return "Виконано для " + name

result = hello("Користувач")
"""

print("--- Виконання DSL ---")
fast.run(dsl_code)

# 3. Інтроспекція (отримання даних з DSL)
print("\n--- Інтроспекція ---")
x_val = fast.get_var("x")
print(f"Змінна x із DSL: {x_val}")

functions = fast.get_funcs()
print(f"Функції в DSL: {list(functions.keys())}")

# 4. Виклик функції DSL безпосередньо з Python
if "hello" in functions:
    res = functions["hello"]("Python-інтеграції")
    print(f"Результат виклику hello з Python: {res}")

# 5. Компіляція та збереження
fast.compile(dsl_code, "compiled_from_api.fastc")
print("\nКод скомпільовано в compiled_from_api.fastc")
