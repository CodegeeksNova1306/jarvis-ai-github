"""
J.A.R.V.I.S. — Main Entry Point
Launches the AI assistant application.
"""

import sys
import os

# Ensure the project directory is on the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    print("=" * 50)
    print("  J.A.R.V.I.S. — Starting up...")
    print("  Just A Rather Very Intelligent System")
    print("=" * 50)

    # Check dependencies
    missing = []
    try:
        import customtkinter
    except ImportError:
        missing.append("customtkinter")

    try:
        import pyttsx3
    except ImportError:
        missing.append("pyttsx3")

    try:
        import speech_recognition
    except ImportError:
        missing.append("SpeechRecognition")

    if missing:
        print(f"\n⚠  Missing packages: {', '.join(missing)}")
        print("   Run: py -m pip install " + " ".join(missing))
        print("   Then try again.\n")
        input("Press Enter to exit...")
        sys.exit(1)

    # Launch the GUI
    from gui import JarvisGUI
    app = JarvisGUI()
    app.run()


if __name__ == "__main__":
    main()
