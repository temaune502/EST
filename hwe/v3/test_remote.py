import time
from client import UDPClient

def main():
    # Налаштування підключення (мають збігатися з сервером)
    SERVER_HOST = '127.0.0.1'
    SERVER_PORT = 5000
    
    # 1. Створюємо клієнт для тестування (імітуємо консоль керування)
    # Формат імені: Group.Name
    tester = UDPClient(
        name="ADMIN.Controller", 
        callback=lambda p: print(f"\n[Отримано відповідь]: {p}"),
        server_host=SERVER_HOST,
        server_port=SERVER_PORT
    )
    
    print(f"\n--- Тестовий клієнт запущений (Підключено до {SERVER_HOST}:{SERVER_PORT}) ---")
    print("Надсилаємо команди до 'WALLPAPER.*' (всі шпалери в групі)")

    # Приклади команд для шпалер
    commands = [
        {"cmd": "load_preset", "name": "matrix_style"},
        {"cmd": "load_preset", "name": "space_vibes"},
        {"cmd": "switch_effect", "name": "digital_rain"},
        {"cmd": "set_show_background", "show": False},
        {"cmd": "switch_effect", "name": "space"},
        {"cmd": "update_widget", "id": "widget_0", "config": {"anchor": "top-left", "x": 40, "y": 40, "time_format": "HH:mm:ss", "time_size": 50}},
        {"cmd": "restart_render"},
        {"cmd": "set_show_background", "show": True}

    ]

    try:
        for cmd in commands:
            print(f"\nНадсилаю команду: {cmd['cmd']}")
            # В новому клієнті метод send(receiver, payload)
            tester.send("WALLPAPER.DESKTOP-4FK1246", cmd)
            time.sleep(2) # Пауза між командами для наочності
            
    except KeyboardInterrupt:
        print("\nЗупинка тесту...")
    finally:
        tester.close()
        print("Тестовий клієнт вимкнено.")

if __name__ == "__main__":
    main()
