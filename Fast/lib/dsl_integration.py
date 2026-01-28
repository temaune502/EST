from client import UDPClient

def create_client(name, callback=None, server_host='127.0.0.1', server_port=5000):
    """Створює екземпляр UDPClient для використання у Fast DSL."""
    # Якщо callback передано як функцію DSL, вона вже є callable об'єктом
    return UDPClient(name=name, callback=callback, server_host=server_host, server_port=server_port)
