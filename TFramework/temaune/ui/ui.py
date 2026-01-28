import os
import platform
import subprocess
import ctypes
from typing import Optional

# Windows-specific imports
if platform.system() == "Windows":
    import winsound
    from ctypes import wintypes
    MessageBoxW = ctypes.windll.user32.MessageBoxW
    
    # MessageBox constants
    MB_OK = 0x00000000
    MB_OKCANCEL = 0x00000001
    MB_YESNO = 0x00000004
    MB_ICONERROR = 0x00000010
    MB_ICONQUESTION = 0x00000020
    MB_ICONWARNING = 0x00000030
    MB_ICONINFORMATION = 0x00000040
    IDYES = 6

    class OPENFILENAMEW(ctypes.Structure):
        _fields_ = [
            ("lStructSize", wintypes.DWORD),
            ("hwndOwner", wintypes.HWND),
            ("hInstance", wintypes.HINSTANCE),
            ("lpstrFilter", wintypes.LPCWSTR),
            ("lpstrCustomFilter", wintypes.LPWSTR),
            ("nMaxCustFilter", wintypes.DWORD),
            ("nFilterIndex", wintypes.DWORD),
            ("lpstrFile", wintypes.LPWSTR),
            ("nMaxFile", wintypes.DWORD),
            ("lpstrFileTitle", wintypes.LPWSTR),
            ("nMaxFileTitle", wintypes.DWORD),
            ("lpstrInitialDir", wintypes.LPCWSTR),
            ("lpstrTitle", wintypes.LPCWSTR),
            ("Flags", wintypes.DWORD),
            ("nFileOffset", wintypes.WORD),
            ("nFileExtension", wintypes.WORD),
            ("lpstrDefExt", wintypes.LPCWSTR),
            ("lCustData", wintypes.LPARAM),
            ("lpfnHook", wintypes.LPVOID),
            ("lpTemplateName", wintypes.LPCWSTR),
            ("pvReserved", wintypes.LPVOID),
            ("dwReserved", wintypes.DWORD),
            ("FlagsEx", wintypes.DWORD),
        ]

def notify_console(message: str):
    """Виводить повідомлення у консоль."""
    print(f"[NOTIFICATION] {message}")

def notify_sound():
    """Відтворює звуковий сигнал."""
    system = platform.system()
    if system == "Windows":
        winsound.Beep(1000, 500)
    elif system == "Darwin":
        os.system("afplay /System/Library/Sounds/Ping.aiff")
    elif system == "Linux":
        try:
            subprocess.run(["paplay", "/usr/share/sounds/freedesktop/stereo/bell.oga"], check=True)
        except:
            try:
                subprocess.run(["beep"], check=True)
            except:
                print("\a", end="")
    else:
        print("\a", end="")

def notify_popup(title: str, message: str):
    """Показує popup-повідомлення."""
    system = platform.system()
    if system == "Windows":
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x40)
    elif system == "Darwin":
        script = f'display notification "{message}" with title "{title}"'
        subprocess.run(["osascript", "-e", script])
    elif system == "Linux":
        try:
            subprocess.run(["notify-send", title, message])
        except FileNotFoundError:
            notify_console(f"[{title}] {message}")
    else:
        notify_console(f"[{title}] {message}")

class Dialogs:
    @staticmethod
    def info(message: str, title: str = "Info"):
        if platform.system() == "Windows":
            return MessageBoxW(0, message, title, MB_OK | MB_ICONINFORMATION)
        else:
            notify_popup(title, message)

    @staticmethod
    def warning(message: str, title: str = "Warning"):
        if platform.system() == "Windows":
            return MessageBoxW(0, message, title, MB_OK | MB_ICONWARNING)
        else:
            notify_console(f"[WARNING] {title}: {message}")

    @staticmethod
    def error(message: str, title: str = "Error"):
        if platform.system() == "Windows":
            return MessageBoxW(0, message, title, MB_OK | MB_ICONERROR)
        else:
            notify_console(f"[ERROR] {title}: {message}")

    @staticmethod
    def confirm(message: str, title: str = "Підтвердження") -> bool:
        """Показує діалогове вікно з кнопками Так/Ні (лише Windows для GUI)."""
        if platform.system() == "Windows":
            result = MessageBoxW(0, message, title, MB_YESNO | MB_ICONQUESTION)
            return result == IDYES
        else:
            # Fallback для консолі
            ans = input(f"{title}: {message} (y/n): ")
            return ans.lower() in ('y', 'yes', 'так')

def open_file_dialog(title="Select file", filter_str="All\0*.*\0\0") -> Optional[str]:
    """Відкриває діалог вибору файлу (лише Windows)."""
    if platform.system() != "Windows":
        return None
        
    ofn = OPENFILENAMEW()
    buffer = ctypes.create_unicode_buffer(260)
    ofn.lStructSize = ctypes.sizeof(OPENFILENAMEW)
    ofn.lpstrFile = ctypes.cast(buffer, wintypes.LPWSTR)
    ofn.nMaxFile = 260
    ofn.lpstrFilter = filter_str
    ofn.nFilterIndex = 1
    ofn.lpstrTitle = title
    if ctypes.windll.comdlg32.GetOpenFileNameW(ctypes.byref(ofn)):
        return buffer.value
    return None
