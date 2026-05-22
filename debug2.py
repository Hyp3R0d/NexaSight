import traceback
import sys

try:
    import tests.test_cosight_integration
    print("IMPORT SUCCESS")
except Exception as e:
    print("IMPORT ERROR:")
    traceback.print_exc()
