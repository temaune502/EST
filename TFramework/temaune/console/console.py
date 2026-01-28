import os
import sys
import getpass
import shutil
import time
from typing import Union, Tuple, Iterable, Optional, Dict, List

class ConsoleColors:
    """ANSI escape коди для кольорового виводу"""
    RESET = '\033[0m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    ITALIC = '\033[3m'
    UNDERLINE = '\033[4m'
    
    # Текст
    BLACK = '\033[30m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    MAGENTA = '\033[35m'
    CYAN = '\033[36m'
    WHITE = '\033[37m'
    
    # Яскраві кольори
    BRIGHT_RED = '\033[91m'
    BRIGHT_GREEN = '\033[92m'
    BRIGHT_YELLOW = '\033[93m'
    BRIGHT_BLUE = '\033[94m'
    BRIGHT_CYAN = '\033[96m'
    BRIGHT_MAGENTA = '\033[95m'
    BRIGHT_WHITE = '\033[97m'

def print_color(text: str, color_code: str = ConsoleColors.WHITE) -> None:
    """Виводить кольоровий текст."""
    sys.stdout.write(f"{color_code}{text}{ConsoleColors.RESET}\n")
    sys.stdout.flush()

def print_error(message: str) -> None:
    print_color(f"ERROR: {message}", ConsoleColors.BRIGHT_RED)

def print_success(message: str) -> None:
    print_color(f"SUCCESS: {message}", ConsoleColors.BRIGHT_GREEN)

def print_warning(message: str) -> None:
    print_color(f"WARNING: {message}", ConsoleColors.BRIGHT_YELLOW)

def ask_input(prompt: str) -> str:
    sys.stdout.write(f"{ConsoleColors.BRIGHT_CYAN}{prompt}{ConsoleColors.RESET}")
    sys.stdout.flush()
    return input()

def ask_password(prompt: str = "Password: ") -> str:
    sys.stdout.write(f"{ConsoleColors.BRIGHT_CYAN}{prompt}{ConsoleColors.RESET}")
    sys.stdout.flush()
    return getpass.getpass("")

def confirm(prompt: str = "Are you sure? (y/n): ") -> bool:
    while True:
        sys.stdout.write(f"{ConsoleColors.BRIGHT_CYAN}{prompt}{ConsoleColors.RESET}")
        sys.stdout.flush()
        response = input().strip().lower()
        if response in ('y', 'yes'):
            return True
        elif response in ('n', 'no'):
            return False
        print_warning("Please enter 'y' or 'n'")

def clear_console() -> None:
    """Очищає консоль."""
    os.system('cls' if os.name == 'nt' else 'clear')

def print_progress(current: int, total: int, width: int = 50) -> None:
    """Малює прогрес-бар."""
    if total == 0: return
    progress = min(current / total, 1.0)
    filled = int(width * progress)
    bar = "█" * filled + "░" * (width - filled)
    sys.stdout.write(f"\r|{bar}| {progress:.1%} ({current}/{total})")
    sys.stdout.flush()
    if current >= total:
        sys.stdout.write("\n")
        sys.stdout.flush()

def print_table(data: List[Dict] | List[List], headers: Optional[List[str]] = None) -> None:
    """Виводить дані у вигляді таблиці."""
    if not data:
        print_warning("No data to display")
        return

    if headers is None:
        if isinstance(data[0], dict):
            headers = list(data[0].keys())
        else:
            headers = [f"Col {i+1}" for i in range(len(data[0]))]

    col_widths = [len(h) for h in headers]
    for row in data:
        row_values = [str(row.get(h, "")) if isinstance(row, dict) else str(item) for h, item in zip(headers, row)]
        for i, v in enumerate(row_values):
            col_widths[i] = max(col_widths[i], len(v))

    header_line = " | ".join(h.ljust(col_widths[i]) for i, h in enumerate(headers))
    separator = "-+-".join("-" * w for w in col_widths)
    
    print_color(header_line, ConsoleColors.BRIGHT_CYAN)
    print(separator)

    for row in data:
        row_values = [str(row.get(h, "")) if isinstance(row, dict) else str(item) for h, item in zip(headers, row)]
        print(" | ".join(v.ljust(col_widths[i]) for i, v in enumerate(row_values)))
