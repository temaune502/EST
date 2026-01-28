import socket

def ping_host(host: str, port: int = 80, timeout: int = 5) -> bool:
    """
    Перевіряє доступність хоста через TCP-з'єднання.
    """
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (socket.timeout, socket.error):
        return False

def check_port(host: str, port: int, timeout: int = 5) -> bool:
    """
    Перевіряє відкриття конкретного порту.
    """
    return ping_host(host, port, timeout)
