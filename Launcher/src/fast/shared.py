import threading

class SharedMemory:
    """
    Потокобезпечне спільне сховище даних для всіх скриптів Fast DSL.
    Реалізовано як Singleton.
    """
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(SharedMemory, cls).__new__(cls)
                cls._instance._data = {}
            return cls._instance
            
    def set(self, key, value):
        """Зберігає значення за ключем."""
        with self._lock:
            self._data[key] = value
            
    def get(self, key, default=None):
        """Повертає значення за ключем."""
        with self._lock:
            return self._data.get(key, default)
            
    def delete(self, key):
        """Видаляє ключ зі сховища."""
        with self._lock:
            if key in self._data:
                del self._data[key]
                return True
            return False
            
    def clear(self):
        """Очищає все сховище."""
        with self._lock:
            self._data.clear()
            
    def keys(self):
        """Повертає список всіх ключів."""
        with self._lock:
            return list(self._data.keys())

    def get_all(self):
        """Повертає копію всього сховища."""
        with self._lock:
            return self._data.copy()

# Глобальний екземпляр для використання в рантаймі
shared_memory = SharedMemory()
