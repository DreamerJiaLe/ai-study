import platform
import sys

print("Hello from my first Docker Sandbox!")
print(f"Python version : {sys.version.split()[0]}")
print(f"OS & Arch      : {platform.system()} / {platform.machine()}")
