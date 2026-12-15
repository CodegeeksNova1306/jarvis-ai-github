"""
J.A.R.V.I.S. — Utility helpers
Provides time, date, greetings, and system information.
"""

import datetime
import platform

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


def get_time() -> str:
    """Return the current time in 12-hour format."""
    now = datetime.datetime.now()
    return now.strftime("%I:%M %p")


def get_date() -> str:
    """Return today's date in a human-friendly format."""
    now = datetime.datetime.now()
    return now.strftime("%A, %B %d, %Y")


def get_greeting() -> str:
    """Return a time-aware greeting."""
    hour = datetime.datetime.now().hour
    if hour < 12:
        return "Good morning, sir."
    elif hour < 17:
        return "Good afternoon, sir."
    elif hour < 21:
        return "Good evening, sir."
    else:
        return "Good night, sir."


def get_system_info() -> str:
    """Return basic system information."""
    lines = []
    lines.append(f"System: {platform.system()} {platform.release()}")
    lines.append(f"Machine: {platform.machine()}")
    lines.append(f"Processor: {platform.processor()}")

    if HAS_PSUTIL:
        cpu = psutil.cpu_percent(interval=0.5)
        mem = psutil.virtual_memory()
        lines.append(f"CPU Usage: {cpu}%")
        lines.append(f"RAM Usage: {mem.percent}% ({_size(mem.used)} / {_size(mem.total)})")

        battery = psutil.sensors_battery()
        if battery:
            plug = "Plugged in" if battery.power_plugged else "On battery"
            lines.append(f"Battery: {battery.percent}% — {plug}")
    else:
        lines.append("(Install psutil for detailed stats)")

    return "\n".join(lines)


def get_battery_info() -> str:
    """Return battery status."""
    if not HAS_PSUTIL:
        return "psutil is not installed. I can't check the battery."
    battery = psutil.sensors_battery()
    if battery is None:
        return "No battery detected — you might be on a desktop."
    plug = "plugged in" if battery.power_plugged else "on battery"
    return f"Battery is at {battery.percent}%, currently {plug}."


def get_cpu_info() -> str:
    """Return CPU usage."""
    if not HAS_PSUTIL:
        return "psutil is not installed. I can't check CPU usage."
    cpu = psutil.cpu_percent(interval=0.5)
    return f"CPU usage is at {cpu}%."


def _size(bytes_val: int) -> str:
    """Convert bytes to human-readable size."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if bytes_val < 1024:
            return f"{bytes_val:.1f} {unit}"
        bytes_val /= 1024
    return f"{bytes_val:.1f} PB"
